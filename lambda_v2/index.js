const { AccessToken } = require('livekit-server-sdk');
const { SecretsManagerClient, GetSecretValueCommand } = require('@aws-sdk/client-secrets-manager');
const { DynamoDBClient, PutItemCommand } = require('@aws-sdk/client-dynamodb');
const crypto = require('crypto');

const secretsClient = new SecretsManagerClient({ region: process.env.AWS_REGION || 'us-east-1' });
const dynamoClient = new DynamoDBClient({ region: process.env.AWS_REGION || 'us-east-1' });

// Cache for secrets to avoid repeated API calls
let secretsCache = null;
let cacheExpiry = 0;
const CACHE_TTL = 5 * 60 * 1000; // 5 minutes

async function getSecrets() {
  const now = Date.now();
  
  if (secretsCache && now < cacheExpiry) {
    return secretsCache;
  }

  try {
    console.log('Retrieving secret: zippygo/livekit_keys');
    const command = new GetSecretValueCommand({ SecretId: 'zippygo/livekit_keys' });
    const response = await secretsClient.send(command);
    const secrets = JSON.parse(response.SecretString);
    
    console.log('✅ Secret retrieved');
    console.log('Available keys:', Object.keys(secrets));
    
    // Log key patterns for debugging (without exposing values)
    const keyPatterns = Object.keys(secrets).map(key => ({
      key,
      hasApiKey: key.toLowerCase().includes('api') && key.toLowerCase().includes('key'),
      hasSecret: key.toLowerCase().includes('secret'),
      length: secrets[key] ? secrets[key].length : 0
    }));
    console.log('Key analysis:', keyPatterns);
    
    secretsCache = secrets;
    cacheExpiry = now + CACHE_TTL;
    
    return secrets;
  } catch (error) {
    console.error('Secret retrieval error:', {
      message: error.message,
      code: error.code,
      statusCode: error.$metadata?.httpStatusCode
    });
    throw error;
  }
}

function deriveRoomName(deviceId) {
  const hash = crypto.createHash('sha256').update(deviceId).digest('hex');
  return `device_${hash.slice(0, 12)}`;
}

exports.handler = async (event, context) => {
  console.log('=== ZippyGo Token Service v2-PRODUCTION ===');
  console.log('Request ID:', context.awsRequestId);
  
  const headers = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'content-type',
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Content-Type': 'application/json'
  };

  // Get HTTP method from API Gateway v2.0 format
  const httpMethod = event.requestContext?.http?.method || event.httpMethod;

  // Handle CORS preflight
  if (httpMethod === 'OPTIONS') {
    return {
      statusCode: 200,
      headers,
      body: ''
    };
  }

  // Only allow POST requests
  if (httpMethod !== 'POST') {
    return {
      statusCode: 405,
      headers,
      body: JSON.stringify({ error: 'Method not allowed' })
    };
  }

  try {
    const body = JSON.parse(event.body || '{}');
    const { deviceId, identity, roomName } = body;

    console.log('Request:', { deviceId: !!deviceId, identity: !!identity, roomName: !!roomName });

    // v2: Device-based authentication (preferred)
    if (deviceId) {
      // Validate deviceId format
      if (typeof deviceId !== 'string' || deviceId.length < 1 || deviceId.length > 100) {
        return {
          statusCode: 400,
          headers,
          body: JSON.stringify({ 
            error: 'Invalid deviceId: must be a string between 1-100 characters' 
          })
        };
      }

      const derivedRoomName = deriveRoomName(deviceId);
      const metadata = typeof body.metadata === 'string' 
        ? JSON.parse(body.metadata) 
        : (body.metadata || {});
      
      // CRITICAL FIX: Use userId from metadata as the participant identity, with fallback
      const derivedIdentity = metadata.userId || `mobile_user_${deviceId}`;
      
      console.log(`Identity: ${derivedIdentity} (from ${metadata.userId ? 'userId' : 'fallback'})`);

      // Store room record in DynamoDB (optional, non-blocking)
      // Using existing zippygo_v2_sessions table or skip if not configured
      const dynamoTableName = process.env.DYNAMODB_TABLE_NAME || 'zippygo_v2_sessions';
      
      if (process.env.ENABLE_DYNAMO_TRACKING === 'true') {
        dynamoClient.send(new PutItemCommand({
          TableName: dynamoTableName,
          Item: {
            session_id: { S: `${deviceId}_${Date.now()}` },
            room_name: { S: derivedRoomName },
            device_id: { S: deviceId },
            user_id: { S: derivedIdentity },
            status: { S: 'token_generated' },
            created_at: { N: Date.now().toString() },
            ttl: { N: Math.floor(Date.now() / 1000 + (24 * 60 * 60)).toString() }
          }
        })).catch(err => console.warn('DynamoDB tracking failed (non-critical):', err.message));
      } else {
        console.log('DynamoDB tracking disabled - set ENABLE_DYNAMO_TRACKING=true to enable');
      }

      // Get API keys and generate token
      const secrets = await getSecrets();
      
      // Try multiple key name patterns for compatibility
      const apiKey = secrets.LIVEKIT_API_KEY || secrets.api_key || secrets.API_KEY || 
                    secrets.apiKey || secrets.livekit_api_key;
      const apiSecret = secrets.LIVEKIT_API_SECRET || secrets.api_secret || secrets.API_SECRET || 
                       secrets.apiSecret || secrets.livekit_api_secret;
      const wsUrl = process.env.LIVEKIT_WS_URL || secrets.LIVEKIT_WS_URL || 'wss://livekit.zippygo.ai';

      console.log('Credential check:');
      console.log('- API Key found:', !!apiKey, apiKey ? `(${apiKey.length} chars)` : '');
      console.log('- API Secret found:', !!apiSecret, apiSecret ? `(${apiSecret.length} chars)` : '');
      console.log('- WS URL:', wsUrl);

      if (!apiKey || !apiSecret) {
        console.error('❌ Missing credentials in secret');
        console.error('Available keys:', Object.keys(secrets));
        console.error('Tried patterns: LIVEKIT_API_KEY, api_key, API_KEY, apiKey, livekit_api_key');
        return {
          statusCode: 500,
          headers,
          body: JSON.stringify({ 
            error: 'Server configuration error - missing LiveKit credentials',
            availableKeys: Object.keys(secrets),
            debug: 'Check secret key names in AWS Secrets Manager'
          })
        };
      }

      // Create access token with the correct identity (userId from frontend)
      const at = new AccessToken(apiKey, apiSecret, { identity: derivedIdentity });
      
      // Add grants for the room
      at.addGrant({
        roomJoin: true,
        room: derivedRoomName,
        canPublish: true,
        canSubscribe: true,
        canPublishData: true, // Essential for JSON responses to frontend
        canUpdateOwnMetadata: true
      });

      const token = await at.toJwt();

      console.log(`✅ Token issued: ${derivedIdentity} → ${derivedRoomName}`);

      return {
        statusCode: 200,
        headers,
        body: JSON.stringify({
          token,
          wsUrl: wsUrl,
          roomName: derivedRoomName,
          deviceId: deviceId,
          identity: derivedIdentity, // This matches what frontend expects
          expiresAt: Math.floor(Date.now() / 1000) + (6 * 60 * 60),
          version: 'v2-production',
          authType: 'device-based'
        })
      };
    }

    // v1: Legacy authentication (backward compatibility)
    if (!identity || !roomName) {
      return {
        statusCode: 400,
        headers,
        body: JSON.stringify({ 
          error: 'Missing required parameters: deviceId (v2) or identity+roomName (v1) are required' 
        })
      };
    }

    // Validate identity format (basic sanitization)
    if (typeof identity !== 'string' || identity.length < 1 || identity.length > 100) {
      return {
        statusCode: 400,
        headers,
        body: JSON.stringify({ 
          error: 'Invalid identity: must be a string between 1-100 characters' 
        })
      };
    }

    // Validate room name format
    if (typeof roomName !== 'string' || roomName.length < 1 || roomName.length > 100) {
      return {
        statusCode: 400,
        headers,
        body: JSON.stringify({ 
          error: 'Invalid roomName: must be a string between 1-100 characters' 
        })
      };
    }

    // Get API keys from Secrets Manager
    const secrets = await getSecrets();
    
    // Try multiple key name patterns for compatibility
    const apiKey = secrets.LIVEKIT_API_KEY || secrets.api_key || secrets.API_KEY || 
                  secrets.apiKey || secrets.livekit_api_key;
    const apiSecret = secrets.LIVEKIT_API_SECRET || secrets.api_secret || secrets.API_SECRET || 
                     secrets.apiSecret || secrets.livekit_api_secret;
    const wsUrl = process.env.LIVEKIT_WS_URL || secrets.LIVEKIT_WS_URL || 'wss://livekit.zippygo.ai';

    if (!apiKey || !apiSecret) {
      return {
        statusCode: 500,
        headers,
        body: JSON.stringify({ 
          error: 'Server configuration error - missing LiveKit credentials'
        })
      };
    }

    // Create access token
    const at = new AccessToken(apiKey, apiSecret, { identity });
    
    // Add grants for the room
    at.addGrant({
      roomJoin: true,
      room: roomName,
      canPublish: true,
      canSubscribe: true,
      canPublishData: true
    });

    const token = await at.toJwt();

    console.log(`v1 Token issued: ${identity} → ${roomName}`);

    return {
      statusCode: 200,
      headers,
      body: JSON.stringify({
        token,
        wsUrl: wsUrl,
        identity,
        roomName,
        expiresAt: Math.floor(Date.now() / 1000) + (6 * 60 * 60),
        version: 'v1',
        authType: 'legacy'
      })
    };

  } catch (error) {
    console.error('ERROR:', error.message);
    console.error('Stack:', error.stack);
    
    return {
      statusCode: 500,
      headers,
      body: JSON.stringify({ 
        error: 'Token generation failed',
        message: error.message,
        requestId: context.awsRequestId
      })
    };
  }
};
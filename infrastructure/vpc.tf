# ZippyGo Voice Agent Infrastructure - VPC Configuration

# VPC
resource "aws_vpc" "zippygo_vpc" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name = "${var.project_name}_vpc"
  }
}

# Internet Gateway
resource "aws_internet_gateway" "zippygo_igw" {
  vpc_id = aws_vpc.zippygo_vpc.id

  tags = {
    Name = "${var.project_name}_igw"
  }
}

# Public Subnets
resource "aws_subnet" "zippygo_public" {
  count = length(var.public_subnet_cidrs)

  vpc_id                  = aws_vpc.zippygo_vpc.id
  cidr_block              = var.public_subnet_cidrs[count.index]
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = {
    Name = "${var.project_name}_public_subnet_${count.index + 1}"
    Type = "Public"
  }
}

# Private Subnets
resource "aws_subnet" "zippygo_private" {
  count = length(var.private_subnet_cidrs)

  vpc_id            = aws_vpc.zippygo_vpc.id
  cidr_block        = var.private_subnet_cidrs[count.index]
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name = "${var.project_name}_private_subnet_${count.index + 1}"
    Type = "Private"
  }
}

# Elastic IPs for NAT Gateways
resource "aws_eip" "zippygo_nat_eip" {
  count = length(var.public_subnet_cidrs)

  domain = "vpc"
  depends_on = [aws_internet_gateway.zippygo_igw]

  tags = {
    Name = "${var.project_name}_nat_eip_${count.index + 1}"
  }
}

# NAT Gateways
resource "aws_nat_gateway" "zippygo_nat" {
  count = length(var.public_subnet_cidrs)

  allocation_id = aws_eip.zippygo_nat_eip[count.index].id
  subnet_id     = aws_subnet.zippygo_public[count.index].id

  tags = {
    Name = "${var.project_name}_nat_gateway_${count.index + 1}"
  }

  depends_on = [aws_internet_gateway.zippygo_igw]
}

# Route Table for Public Subnets
resource "aws_route_table" "zippygo_public_rt" {
  vpc_id = aws_vpc.zippygo_vpc.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.zippygo_igw.id
  }

  tags = {
    Name = "${var.project_name}_public_route_table"
  }
}

# Route Table Associations for Public Subnets
resource "aws_route_table_association" "zippygo_public_rta" {
  count = length(var.public_subnet_cidrs)

  subnet_id      = aws_subnet.zippygo_public[count.index].id
  route_table_id = aws_route_table.zippygo_public_rt.id
}

# Route Tables for Private Subnets
resource "aws_route_table" "zippygo_private_rt" {
  count = length(var.private_subnet_cidrs)

  vpc_id = aws_vpc.zippygo_vpc.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.zippygo_nat[count.index].id
  }

  tags = {
    Name = "${var.project_name}_private_route_table_${count.index + 1}"
  }
}

# Route Table Associations for Private Subnets
resource "aws_route_table_association" "zippygo_private_rta" {
  count = length(var.private_subnet_cidrs)

  subnet_id      = aws_subnet.zippygo_private[count.index].id
  route_table_id = aws_route_table.zippygo_private_rt[count.index].id
}
#!/bin/bash

# Generate SSL Certificates for Kuzu Python API Server
# This script creates self-signed certificates for development/testing

set -e

# Configuration
CERT_DIR="ssl"
CERT_FILE="cert.pem"
KEY_FILE="key.pem"
DAYS=365
KEY_SIZE=2048

# Default certificate details
COUNTRY="US"
STATE="California"
CITY="San Francisco"
ORGANIZATION="Development"
COMMON_NAME="localhost"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to show usage
show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -d, --days DAYS           Certificate validity in days (default: 365)"
    echo "  -s, --key-size SIZE       RSA key size in bits (default: 2048)"
    echo "  -c, --country COUNTRY     Country code (default: US)"
    echo "  -S, --state STATE         State/province (default: California)"
    echo "  -C, --city CITY           City (default: San Francisco)"
    echo "  -o, --org ORGANIZATION    Organization name (default: Development)"
    echo "  -n, --name COMMON_NAME    Common name (default: localhost)"
    echo "  -o, --output DIR          Output directory (default: ssl)"
    echo "  -h, --help                Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                                    # Generate with defaults"
    echo "  $0 --days 730 --name api.example.com  # Generate for 2 years with custom name"
    echo "  $0 --output /etc/ssl/kuzu             # Generate in custom directory"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -d|--days)
            DAYS="$2"
            shift 2
            ;;
        -s|--key-size)
            KEY_SIZE="$2"
            shift 2
            ;;
        -c|--country)
            COUNTRY="$2"
            shift 2
            ;;
        -S|--state)
            STATE="$2"
            shift 2
            ;;
        -C|--city)
            CITY="$2"
            shift 2
            ;;
        -o|--org)
            ORGANIZATION="$2"
            shift 2
            ;;
        -n|--name)
            COMMON_NAME="$2"
            shift 2
            ;;
        -o|--output)
            CERT_DIR="$2"
            shift 2
            ;;
        -h|--help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Check if OpenSSL is installed
if ! command -v openssl &> /dev/null; then
    print_error "OpenSSL is not installed. Please install OpenSSL first."
    exit 1
fi

# Create certificate directory
print_status "Creating certificate directory: $CERT_DIR"
mkdir -p "$CERT_DIR"

# Generate private key
print_status "Generating RSA private key (${KEY_SIZE} bits)..."
openssl genrsa -out "$CERT_DIR/$KEY_FILE" "$KEY_SIZE"
print_success "Private key generated: $CERT_DIR/$KEY_FILE"

# Generate self-signed certificate
print_status "Generating self-signed certificate..."
openssl req -new -x509 -key "$CERT_DIR/$KEY_FILE" -out "$CERT_DIR/$CERT_FILE" \
    -days "$DAYS" \
    -subj "/C=$COUNTRY/ST=$STATE/L=$CITY/O=$ORGANIZATION/CN=$COMMON_NAME"

print_success "Certificate generated: $CERT_DIR/$CERT_FILE"

# Set proper permissions
print_status "Setting file permissions..."
chmod 600 "$CERT_DIR/$KEY_FILE"
chmod 644 "$CERT_DIR/$CERT_FILE"
print_success "File permissions set"

# Display certificate information
print_status "Certificate details:"
echo "  Common Name: $COMMON_NAME"
echo "  Organization: $ORGANIZATION"
echo "  Location: $CITY, $STATE, $COUNTRY"
echo "  Valid for: $DAYS days"
echo "  Key size: $KEY_SIZE bits"
echo ""

# Verify certificate
print_status "Verifying certificate..."
if openssl x509 -in "$CERT_DIR/$CERT_FILE" -text -noout &> /dev/null; then
    print_success "Certificate verification passed"
else
    print_error "Certificate verification failed"
    exit 1
fi

# Show certificate expiration
print_status "Certificate expiration:"
openssl x509 -in "$CERT_DIR/$CERT_FILE" -noout -dates

echo ""
print_success "SSL certificates generated successfully!"
echo ""
echo "To start the Kuzu API server with HTTPS:"
echo "  python kuzu_neo4j_server.py ./your_database --ssl-cert $CERT_DIR/$CERT_FILE --ssl-key $CERT_DIR/$KEY_FILE"
echo ""
echo "To test the HTTPS endpoint:"
echo "  curl -k -X POST https://localhost:8443/kuzudb/testdb \\"
echo "    -H \"Content-Type: application/json\" \\"
echo "    -d '{\"query\": \"CALL schema\"}'"
echo ""
print_warning "Note: Self-signed certificates are for development only. Use proper certificates for production." 
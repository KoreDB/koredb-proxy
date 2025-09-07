# HTTPS Setup Guide for Kuzu Python API Server

This guide explains how to serve the Kuzu Python API with HTTPS using SSL/TLS certificates.

## Quick Start

### 1. Basic HTTPS Setup
```bash
# Start server with SSL certificates
python kuzu_neo4j_server.py ./my_kuzu_db --ssl-cert cert.pem --ssl-key key.pem
```

### 2. Custom Port
```bash
# Use custom port for HTTPS (default is 8443)
python kuzu_neo4j_server.py ./my_kuzu_db --ssl-cert cert.pem --ssl-key key.pem --port 9443
```

### 3. Encrypted Private Key
```bash
# If your private key is password-protected
python kuzu_neo4j_server.py ./my_kuzu_db --ssl-cert cert.pem --ssl-key key.pem --ssl-password mypassword
```

## SSL Certificate Options

### Option 1: Self-Signed Certificates (Development)

Generate self-signed certificates for development/testing:

```bash
# Generate private key
openssl genrsa -out key.pem 2048

# Generate self-signed certificate
openssl req -new -x509 -key key.pem -out cert.pem -days 365 -subj "/C=US/ST=State/L=City/O=Organization/CN=localhost"

# Start server with self-signed certificates
python kuzu_neo4j_server.py ./my_kuzu_db --ssl-cert cert.pem --ssl-key key.pem
```

### Option 2: Let's Encrypt Certificates (Production)

For production use, obtain free certificates from Let's Encrypt:

```bash
# Install certbot
sudo apt-get install certbot

# Obtain certificate for your domain
sudo certbot certonly --standalone -d yourdomain.com

# Start server with Let's Encrypt certificates
python kuzu_neo4j_server.py ./my_kuzu_db \
  --ssl-cert /etc/letsencrypt/live/yourdomain.com/fullchain.pem \
  --ssl-key /etc/letsencrypt/live/yourdomain.com/privkey.pem
```

### Option 3: Commercial SSL Certificates

If you have commercial SSL certificates:

```bash
# Start server with commercial certificates
python kuzu_neo4j_server.py ./my_kuzu_db \
  --ssl-cert /path/to/your/certificate.crt \
  --ssl-key /path/to/your/private.key
```

## Command Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--port` | Port to run the server on | 2899 (HTTP) / 8443 (HTTPS) |
| `--host` | Host to bind to | 0.0.0.0 |
| `--ssl-cert` | Path to SSL certificate file | None |
| `--ssl-key` | Path to SSL private key file | None |
| `--ssl-password` | Password for encrypted private key | None |

## Examples

### Development Setup
```bash
# Create self-signed certificates
openssl genrsa -out dev-key.pem 2048
openssl req -new -x509 -key dev-key.pem -out dev-cert.pem -days 365 -subj "/CN=localhost"

# Start development server with HTTPS
python kuzu_neo4j_server.py ./dev_db --ssl-cert dev-cert.pem --ssl-key dev-key.pem
```

### Production Setup
```bash
# Start production server with Let's Encrypt certificates
python kuzu_neo4j_server.py /data/production_db \
  --ssl-cert /etc/letsencrypt/live/api.yourdomain.com/fullchain.pem \
  --ssl-key /etc/letsencrypt/live/api.yourdomain.com/privkey.pem \
  --port 443
```

### Docker Setup
```dockerfile
# Dockerfile example
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY kuzu_neo4j_server.py .
COPY ssl/ ./ssl/

EXPOSE 8443

CMD ["python", "kuzu_neo4j_server.py", "/data/kuzu_db", \
     "--ssl-cert", "/app/ssl/cert.pem", \
     "--ssl-key", "/app/ssl/key.pem", \
     "--port", "8443"]
```

## Testing HTTPS

### Test with curl
```bash
# Test HTTPS endpoint
curl -k -X POST https://localhost:8443/kuzudb/testdb \
  -H "Content-Type: application/json" \
  -d '{"query": "CALL schema"}'

# Test with proper certificate validation
curl -X POST https://yourdomain.com/kuzudb/testdb \
  -H "Content-Type: application/json" \
  -d '{"query": "CALL schema"}'
```

### Test with Python
```python
import requests

# Test HTTPS endpoint (ignore SSL verification for self-signed)
response = requests.post(
    'https://localhost:8443/kuzudb/testdb',
    json={'query': 'CALL schema'},
    verify=False  # Only for self-signed certificates
)
print(response.json())

# Test with proper certificate validation
response = requests.post(
    'https://yourdomain.com/kuzudb/testdb',
    json={'query': 'CALL schema'}
)
print(response.json())
```

## Security Considerations

### 1. Certificate Security
- Keep private keys secure and restrict access
- Use strong passwords for encrypted private keys
- Regularly renew certificates (especially Let's Encrypt)
- Use appropriate key sizes (2048 bits minimum)

### 2. Server Security
- Run server with minimal privileges
- Use firewall rules to restrict access
- Monitor SSL certificate expiration
- Keep Python and dependencies updated

### 3. Client Security
- Always verify SSL certificates in production
- Use certificate pinning for critical applications
- Implement proper error handling for SSL failures

## Troubleshooting

### Common Issues

1. **Certificate not found**
   ```
   SSL configuration error: SSL certificate file not found: cert.pem
   ```
   **Solution**: Check file path and permissions

2. **Private key password required**
   ```
   Failed to load SSL certificates: [SSL] PEM lib (_ssl.c:4049)
   ```
   **Solution**: Add `--ssl-password` parameter

3. **Permission denied**
   ```
   Failed to load SSL certificates: [Errno 13] Permission denied
   ```
   **Solution**: Check file permissions and ownership

4. **Port already in use**
   ```
   [Errno 98] Address already in use
   ```
   **Solution**: Use different port with `--port` option

### Debug Commands

```bash
# Check certificate validity
openssl x509 -in cert.pem -text -noout

# Check private key
openssl rsa -in key.pem -check

# Test SSL connection
openssl s_client -connect localhost:8443 -servername localhost

# Check certificate expiration
openssl x509 -in cert.pem -noout -dates
```

## Integration with Reverse Proxy

### Nginx Configuration
```nginx
server {
    listen 443 ssl;
    server_name yourdomain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://localhost:2899;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### Apache Configuration
```apache
<VirtualHost *:443>
    ServerName yourdomain.com
    
    SSLEngine on
    SSLCertificateFile /path/to/cert.pem
    SSLCertificateKeyFile /path/to/key.pem
    
    ProxyPass / http://localhost:2899/
    ProxyPassReverse / http://localhost:2899/
</VirtualHost>
```

## Monitoring and Maintenance

### Certificate Renewal Script
```bash
#!/bin/bash
# renew_cert.sh

# Renew Let's Encrypt certificate
certbot renew

# Restart Kuzu API server
systemctl restart kuzu-api

# Check certificate expiration
openssl x509 -in /etc/letsencrypt/live/yourdomain.com/cert.pem -noout -dates
```

### Health Check Script
```bash
#!/bin/bash
# health_check.sh

# Test HTTPS endpoint
response=$(curl -s -o /dev/null -w "%{http_code}" https://yourdomain.com/kuzudb/testdb)

if [ $response -eq 200 ]; then
    echo "HTTPS API is healthy"
    exit 0
else
    echo "HTTPS API is not responding"
    exit 1
fi
```

## Best Practices

1. **Use Let's Encrypt for production** - Free, automated, and trusted
2. **Set up automatic renewal** - Prevent certificate expiration
3. **Monitor certificate expiration** - Set up alerts
4. **Use strong cipher suites** - Configure modern SSL/TLS settings
5. **Implement proper logging** - Monitor SSL connections and errors
6. **Regular security updates** - Keep all components updated
7. **Backup certificates** - Store certificates securely
8. **Test thoroughly** - Verify HTTPS works in all environments 
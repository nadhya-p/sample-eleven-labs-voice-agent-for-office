# Backend — AWS SAM

Serverless backend for the office voice agent. Provides calendar availability and appointment booking via API Gateway + Lambda + DynamoDB.

## Deploy

```bash
cd backend
sam build
sam deploy --guided
```

## Seed Sample Data

After deploying, invoke the seed function to populate some booked slots:

```bash
aws lambda invoke --function-name <SeedFunctionName from outputs> /dev/null
```

## Authentication

All endpoints are protected by a Lambda authorizer. A bearer token is auto-generated in Secrets Manager during deployment.

After deploying, retrieve the token:

```bash
aws secretsmanager get-secret-value --secret-id office-agent/api-token --query SecretString --output text
```

In ElevenLabs, configure each server tool with the header:

```
Authorization: Bearer <your-token>
```

## Endpoints

Both endpoints accept POST with JSON body.

### POST /availability
```json
{ "date": "2024-12-02" }
```
Returns available time slots for that date.

### POST /appointments
```json
{
  "date": "2024-12-02",
  "time_slot": "11:00",
  "client_name": "Marie Dupont",
  "service": "Family Law consultation"
}
```
Books the slot. Returns 409 if already taken.

## ElevenLabs Tool Configuration

In the ElevenLabs dashboard, add these as Server Tools pointing to your API Gateway URL:

| Tool Name | Method | Path | Description |
|-----------|--------|------|-------------|
| check_availability | POST | /availability | Check open appointment slots for a date |
| book_appointment | POST | /appointments | Book an appointment slot |

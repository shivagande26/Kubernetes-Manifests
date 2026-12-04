# Set your variables
export QUEUE_URL="https://sqs.us-east-1.amazonaws.com/486560520937/test"
export AWS_REGION="us-east-1"

# Send 20 messages
for i in $(seq 1 20); do
  aws sqs send-message \
    --queue-url $QUEUE_URL \
    --region $AWS_REGION \
    --message-body "Test message #$i - $(date)"
  echo "Sent message $i"
done

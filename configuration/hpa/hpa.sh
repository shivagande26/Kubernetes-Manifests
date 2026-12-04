for i in {1..1000}; do curl -s -o /dev/null -w "%{http_code}\n" http://34.238.190.249:32320/; done

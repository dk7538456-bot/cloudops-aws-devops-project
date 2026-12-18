# Web log parsing and Linux troubleshooting lab

This lab covers Python file handling, regular expressions, dictionaries/counters, HTTP status codes, and a practical first step for investigating a slow or failing web service.

## Run the parser

From the repository root:

\`\`\`sh
python scripts/log_parser.py examples/access.log
python scripts/log_parser.py examples/access.log --suspicious-threshold 2
python scripts/log_parser.py examples/access.log --json
\`\`\`

The parser supports Apache/Nginx Combined Log Format, reports malformed lines, counts status codes and 4xx/5xx responses, and lists clients with repeated errors. It does not block IP addresses or claim malicious intent. A high error count is a triage clue that needs context, not proof of abuse. The sample addresses are reserved documentation ranges.

To parse a live log from an authorized Linux host, copy it to a safe local environment or stream it with least privilege:

\`\`\`sh
sudo tail -n 5000 /var/log/nginx/access.log | python scripts/log_parser.py -
\`\`\`

Do not publish real user IPs, tokens, query strings, or customer data in this repository. Redact or synthesize logs before sharing.

## Troubleshooting practice

Scenario: users report intermittent 5xx responses. Explain your approach and use these commands on an authorized Linux host:

\`\`\`sh
sudo systemctl status nginx
sudo journalctl -u nginx --since "15 minutes ago"
sudo tail -n 200 /var/log/nginx/error.log
df -h
free -m
top
ss -ltnp
\`\`\`

Compare the time window and status counts, inspect server error logs, check CPU/memory/disk and listening sockets, then verify the upstream service and network path. State what each observation proves and what it does not prove. Avoid restarting services or changing firewall rules before preserving evidence and understanding impact.

## Limitations

The parser intentionally handles the common combined-log shape and does not parse every custom Nginx/Apache format. It summarizes locally and performs no network calls. Reverse proxies may log the proxy address instead of the originating client; trust forwarded headers only when the proxy chain is known and configured. It is a learning aid, not an intrusion detector.

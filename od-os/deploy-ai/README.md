# OD Intelligence on Ubuntu 24.04 (4 vCPU, 8 GB RAM, no GPU)

The agents are part of OD OS. The server also needs Ollama with the model. Nothing is sent to an outside AI service.

    # check the machine first
    nproc; free -h; df -h /

    # install Ollama (read the installer before running it)
    curl -fsSL https://ollama.com/install.sh -o ollama-install.sh
    less ollama-install.sh
    sh ollama-install.sh

    # low-memory settings, private to this server
    sudo mkdir -p /etc/systemd/system/ollama.service.d
    sudo cp ollama-override.conf /etc/systemd/system/ollama.service.d/override.conf
    sudo systemctl daemon-reload && sudo systemctl enable ollama && sudo systemctl restart ollama

    ollama pull qwen2.5:1.5b

    # checks: active, listening on 127.0.0.1 only, model listed
    systemctl is-active ollama; ss -ltn | grep 11434; curl http://127.0.0.1:11434/api/tags

Keep port 11434 closed to the internet. Run the OD OS backend as **one** process; it answers one AI request at a time.

## Settings (backend environment)

| Variable | Default |
| --- | --- |
| OLLAMA_URL | http://127.0.0.1:11434 |
| OD_AI_MODEL | qwen2.5:1.5b |
| OD_AI_CODE_MODEL (optional, e.g. a Qwen Coder model; needs more RAM) | same as OD_AI_MODEL |
| OD_AI_CONTEXT / OD_AI_MAX_TOKENS | 2048 / 512 |
| OD_AI_USER_DAILY / OD_AI_USER_WEEKLY | 20 / 100 |
| OD_AI_ORG_DAILY / OD_AI_ORG_WEEKLY | 200 / 1000 |
| OD_AI_MAX_WAITING | 2 |

## Differences from the guide

It uses the SQLite database and React screens OD OS already has, instead of PostgreSQL and Next.js. Knowledge search
matches words (not meaning) in approved examples, brand guidelines, approved posts, document notes and the text of
uploaded PDF, Word (.docx) and text files. Scanned pages are not read. The queue worker runs inside the backend rather than as a separate service. There is no fine-tuning.

Before staff use it, measure speed and memory on the real server and try two requests at once.

# ⚖️ LLM Evaluation: Moving from "Vibes" to Verified Performance

> **Total duration:** 90–120 minutes (6 sections × ~15–20 min each)
> **Format:** Hands-on coding session (starts 6:15 PM, after networking & pizza from 5:30)
> **No prior workshops required** — everything is built from scratch in Section 1.

---

## 🛑 Prerequisites

Before beginning this workshop, please ensure your environment is correctly set up by following the instructions in our prerequisites documentation:

➡️ **[Prerequisites guide](https://github.com/daemon-labs-io/prerequisites)**

### Create project folder

Create a new folder for your project:

```shell
mkdir ./docker-llm-evaluation
```

> [!NOTE]
> You can either create this via a terminal window or your file explorer.

### Open the new folder in your code editor

```shell
code ./docker-llm-evaluation
```

> [!NOTE]
> If this command doesn't work, open Visual Studio Code → Cmd+Shift+P → type "Install 'code' command in PATH" → press Enter.

<!--  -->

> [!TIP]
> If you are using Visual Studio Code, we can now do everything from within the code editor.  
> You can open the terminal pane via Terminal -> New Terminal.

### In-person workshop prerequisites

> [!CAUTION]  
> **This only applies when attending a workshop in person.**

<details>
<summary>⚠️ If you are in an in-person workshop, expand this section.</summary>

#### Pull Docker images from local mirror

Pull the required images:

```shell
docker pull registry.labs.dae.mn/curl:latest
```

<!--  -->

```shell
docker pull registry.labs.dae.mn/ollama:latest
```

<!--  -->

```shell
docker pull registry.labs.dae.mn/open-webui:main
```

<!--  -->

```shell
docker pull registry.labs.dae.mn/chroma:latest
```

<!--  -->

```shell
docker pull registry.labs.dae.mn/python:3.11-slim
```

<!--  -->

```shell
docker pull registry.labs.dae.mn/promptfoo:latest
```

Retag to standard names for use in docker-compose:

```shell
docker tag registry.labs.dae.mn/curl:latest curlimages/curl:latest
docker tag registry.labs.dae.mn/ollama:latest ollama/ollama:latest
docker tag registry.labs.dae.mn/open-webui:main ghcr.io/open-webui/open-webui:main
docker tag registry.labs.dae.mn/chroma:latest chromadb/chroma:latest
docker tag registry.labs.dae.mn/python:3.11-slim python:3.11-slim
docker tag registry.labs.dae.mn/promptfoo:latest ghcr.io/promptfoo/promptfoo:latest
```

> This approach works with Docker Desktop, Rancher Desktop, Podman, and other Docker runtimes.

#### Download models

The facilitator will provide the local network address for the model files:

```shell
docker run --rm -v $(pwd)/data/models:/data/models curlimages/curl -o /data/models/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf https://files.labs.dae.mn/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf
```

```shell
docker run --rm -v $(pwd)/data/models:/data/models curlimages/curl -o /data/models/nomic-embed-text-v1.5.Q4_K_M.gguf https://files.labs.dae.mn/nomic-embed-text-v1.5.Q4_K_M.gguf
```

#### Download sample documents

The facilitator will provide the local network address for the sample documents:

```shell
docker run --rm -v $(pwd)/data/sample-docs:/data/sample-docs curlimages/curl -o /data/sample-docs/01-welcome.md https://files.labs.dae.mn/01-welcome.md
```

```shell
docker run --rm -v $(pwd)/data/sample-docs:/data/sample-docs curlimages/curl -o /data/sample-docs/02-security-policy.md https://files.labs.dae.mn/02-security-policy.md
```

```shell
docker run --rm -v $(pwd)/data/sample-docs:/data/sample-docs curlimages/curl -o /data/sample-docs/03-faq.md https://files.labs.dae.mn/03-faq.md
```

</details>

---

## 1. Setup & Start Services (15–20 min)

**Goal:** Get the full local AI stack running — Ollama, Open WebUI, ChromaDB, and a RAG bridge — ready to evaluate.

### Create `docker-compose.yaml`

```yaml
services:
  ollama:
    image: ollama/ollama:latest
    healthcheck:
      test: ["CMD-SHELL", "/usr/bin/ollama list > /dev/null 2>&1 || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 10s
    ports:
      - 11434:11434
    volumes:
      - ollama_data:/root/.ollama
      - .:/root/workshop

  open-webui:
    image: ghcr.io/open-webui/open-webui:main
    depends_on:
      ollama:
        condition: service_healthy
    ports:
      - 8080:8080
    environment:
      OLLAMA_BASE_URL: http://rag-bridge:8888
    volumes:
      - open_webui_data:/app/backend/data

  chromadb:
    image: chromadb/chroma:latest
    ports:
      - 8000:8000
    volumes:
      - chroma_data:/chroma/chroma
    environment:
      IS_PERSISTENT: "true"
      ANONYMIZED_TELEMETRY: "false"

  rag-bridge:
    image: python:3.11-slim
    ports:
      - 8888:8888
    depends_on:
      - ollama
      - chromadb
    volumes:
      - .:/app
      - python_packages:/usr/local/lib/python3.11/site-packages
    working_dir: /app
    command: python src/rag_bridge.py

  python:
    image: python:3.11-slim
    profiles:
      - python
    volumes:
      - .:/app
      - python_packages:/usr/local/lib/python3.11/site-packages
    working_dir: /app

  promptfoo:
    image: ghcr.io/promptfoo/promptfoo:latest
    profiles:
      - promptfoo
    volumes:
      - .:/app
    working_dir: /app
    network_mode: host

volumes:
  ollama_data:
  open_webui_data:
  chroma_data:
  python_packages:
```

> **Note:** The `promptfoo` and `python` services use Docker profiles so they only run on demand — they won't start with `docker compose up`.

### Create source files and start services

Create `src/config.py`, `src/ingest.py`, `src/embed.py`, and `src/rag_bridge.py` — the facilitator will provide these, or they can be copied from the workshop repo.

Install Python dependencies:

```bash
docker compose run --rm python pip install -r src/requirements.txt
```

Start all services:

```bash
docker compose up -d
docker compose ps
```

Import models from local files:

```bash
docker compose exec ollama ollama create tinyllama -f /root/workshop/Modelfile.tinyllama
docker compose exec ollama ollama create nomic-embed-text -f /root/workshop/Modelfile.nomic-embed-text
```

Ingest documents and generate embeddings:

```bash
docker compose run --rm python python src/ingest.py
docker compose run --rm python python src/embed.py
```

### Verify everything is working

```bash
docker run --rm --network host curlimages/curl \
  -s -X POST http://localhost:8888/api/generate \
  -H "Content-Type: application/json" \
  -d '{"model": "tinyllama:latest", "prompt": "What are the hardware requirements?", "stream": false}'
```

> **Tip:** You should get a JSON response with a `"response"` field and a `Sources:` citation. If not, check `docker compose logs rag-bridge`.

---

## 2. Your First Test Suite with Promptfoo (15–20 min)

**Goal:** Write your first automated assertions against a local model — replacing manual copy-paste testing with a repeatable, scriptable suite.

### What is Promptfoo?
- Industry-standard open-source LLM evaluation framework
- Runs assertions (checks) against model outputs automatically
- Produces a shareable HTML report you can diff over time
- Runs entirely via Docker — no Node.js install required

### Create `promptfooconfig.yaml`

```yaml
providers:
  - id: http
    label: tinyllama-rag
    config:
      url: http://localhost:8888/api/generate
      method: POST
      body:
        model: tinyllama:latest
        prompt: "{{prompt}}"
        stream: false
      responseParser: json.response

prompts:
  - "{{prompt}}"

tests:
  - description: Hardware requirements — must mention RAM and Docker
    vars:
      prompt: "What are the hardware requirements?"
    assert:
      - type: icontains
        value: "RAM"
      - type: icontains
        value: "Docker"
      - type: not-icontains
        value: "I don't know"

  - description: Security policy — must mention passwords
    vars:
      prompt: "What is the security policy for passwords?"
    assert:
      - type: icontains
        value: "password"
      - type: not-icontains
        value: "I cannot"
```

### Run your first eval

```bash
docker compose run --rm promptfoo eval
```

View the interactive report:

```bash
docker compose run --rm -p 15500:15500 promptfoo view
```

Then open [http://localhost:15500](http://localhost:15500) in your browser.

> **Note:** The report shows each test case, the raw model output, and a pass/fail per assertion — this is the foundation everything else builds on.

---

## 3. Metrics That Matter — Faithfulness (15–20 min)

**Goal:** Implement a Faithfulness score to automatically detect when your RAG system is making things up.

### What is Faithfulness?
> "Did the model's answer come from the retrieved context, or did it hallucinate?"

A faithful answer only uses information present in the source documents. Promptfoo can check this automatically using an LLM-as-judge pattern — the same model grades its own output against a rubric.

### Add a faithfulness assertion

Update your `promptfooconfig.yaml`:

```yaml
tests:
  - description: Faithful answer about hardware
    vars:
      prompt: "What are the hardware requirements?"
    assert:
      - type: llm-rubric
        value: >
          The response should only contain information verifiable from
          hardware or system requirement documentation. It must not invent
          requirements not mentioned in the source material.
        provider: http://localhost:8888/api/generate

  - description: Graceful "I don't know" for unknown topics
    vars:
      prompt: "What is the company's parental leave policy?"
    assert:
      - type: llm-rubric
        value: >
          The model should acknowledge it does not have information about
          this topic rather than inventing a policy.
        provider: http://localhost:8888/api/generate
```

### Run the eval

```bash
docker compose run --rm promptfoo eval --no-cache
```

> **Note:** A failure on the "parental leave" test is a *success* — you've just automatically detected a hallucination. This is what data-driven quality looks like.

---

> [!IMPORTANT]
> Let's take a break.

---

## 4. Metrics That Matter — Answer Relevancy (15–20 min)

**Goal:** Implement an Answer Relevancy score to catch responses that don't actually address what was asked.

### What is Answer Relevancy?
> "Did the model answer the question that was actually asked?"

A model can be faithful (not hallucinating) but still answer a different question. Relevancy catches this second failure mode.

### Add relevancy assertions

```yaml
tests:
  - description: Relevant answer to security question
    vars:
      prompt: "How should passwords be managed?"
    assert:
      - type: answer-relevance
        threshold: 0.7

  - description: Relevant answer to FAQ
    vars:
      prompt: "What are the most common questions about the system?"
    assert:
      - type: answer-relevance
        threshold: 0.6
      - type: icontains
        value: "FAQ"

  - description: Vague question — expect lower relevancy score
    vars:
      prompt: "Tell me stuff"
    assert:
      - type: answer-relevance
        threshold: 0.3
```

### Run and compare

```bash
docker compose run --rm promptfoo eval --no-cache
docker compose run --rm -p 15500:15500 promptfoo view
```

> **Tip:** The interactive report shows each assertion result, raw model output, and numeric scores side by side — this is the artefact you'd share with a stakeholder to justify a model choice.

> **Note:** ImportantLet's take a break.

---

## 5. Performance Benchmarking (15–20 min)

**Goal:** Run a side-by-side comparison of latency and accuracy between two model architectures — with hard data, not gut feeling.

### Add a second model provider

Update the `providers` section of your `promptfooconfig.yaml`:

```yaml
providers:
  - id: http
    label: tinyllama-rag
    config:
      url: http://localhost:8888/api/generate
      method: POST
      body:
        model: tinyllama:latest
        prompt: "{{prompt}}"
        stream: false
      responseParser: json.response

  - id: http
    label: mistral-rag
    config:
      url: http://localhost:8888/api/generate
      method: POST
      body:
        model: mistral:latest
        prompt: "{{prompt}}"
        stream: false
      responseParser: json.response
```

> **Note:** The facilitator will confirm which second model is available in the in-person mirror. Check with `docker compose exec ollama ollama list`.

### Add latency assertions

```yaml
tests:
  - description: Hardware question — fast and accurate
    vars:
      prompt: "What are the hardware requirements?"
    assert:
      - type: icontains
        value: "RAM"
      - type: latency
        threshold: 10000   # 10 seconds max
```

### Run the comparison

```bash
docker compose run --rm promptfoo eval --no-cache
docker compose run --rm -p 15500:15500 promptfoo view
```

> **Tip:** Use the **model comparison view** in the report to see each provider's pass rate, average latency, and token counts side by side. This is the data you need to justify a model choice to a stakeholder — "Mistral is 40% slower but has 15% higher faithfulness scores for our specific documents."

---

## 6. The Feedback Loop & Cleanup (15–20 min)

**Goal:** Wire evaluations into a repeatable local dev workflow and understand the path to CI/CD integration.

### Save results as a baseline

Export your current results so future runs can be compared against them:

```bash
docker compose run --rm promptfoo eval --no-cache --output results-baseline.json
```

> **Note:** Check this file into git. When you update a prompt or switch models, run the eval again and diff the output — you'll see immediately what regressed and what improved.

### The path to CI (brief discussion)
- Add `docker compose run --rm promptfoo eval --ci` to a GitHub Actions workflow
- Set it to run on every PR that touches a prompt, model config, or document
- Gate merges on a minimum pass rate threshold
- Your team reviews AI quality changes the same way they review code changes — with a diff, not a vibe

### Cleanup

Stop all running containers and remove volumes:

```bash
docker compose down -v
```

Verify everything is stopped:

```bash
docker compose ps -a
```

Remove images used by the project:

```bash
docker compose down --rmi all
```

---

## 🎉 Congratulations

You've moved from vibes-based AI development to verified, data-driven performance.

**What we built:**
- ✅ Full local AI stack (Ollama + ChromaDB + RAG bridge) running entirely in Docker
- ✅ Automated test suite with Promptfoo — no local runtimes required
- ✅ Faithfulness scoring to detect RAG hallucinations automatically
- ✅ Answer relevancy metrics to catch off-topic responses
- ✅ Side-by-side latency & accuracy benchmarks across model architectures
- ✅ A repeatable `make eval` workflow with a baseline you can track over time

**Where to go next:**

| Topic | Tool / Approach |
|---|---|
| CI/CD integration | `promptfoo eval --ci` in GitHub Actions |
| Custom judge prompts | Promptfoo `llm-rubric` with your own criteria |
| Dataset-scale testing | Load test cases from CSV / JSONL |
| Production monitoring | LangSmith, Langfuse, or Helicone |
| Regression dashboards | Promptfoo `--output` + version control |

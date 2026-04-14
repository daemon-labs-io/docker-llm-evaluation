# ⚖️ LLM Evaluation: Moving from "Vibes" to Verified Performance

---

## 🛑 Prerequisites

Before beginning this workshop, please ensure your environment is correctly set up by following the instructions in our prerequisites documentation:

➡️ **[Prerequisites guide](https://github.com/daemon-labs-io/prerequisites)**

### Clone this repository

```shell
git clone https://github.com/daemon-labs-io/docker-llm-evaluation.git
```

### Open the folder in your code editor

```shell
code ./docker-llm-evaluation
```

> [!WARNING]
> If this command doesn't work, open Visual Studio Code → Cmd+Shift+P → type "Install 'code' command in PATH" → press Enter.

<!--  -->

> [!TIP]
> If you are using Visual Studio Code, we can now do everything from within the code editor.  
> You can open the terminal pane via Terminal → New Terminal.

### In-person workshop prerequisites

> [!IMPORTANT]  
> **Not at an in-person workshop? [Skip this section](#1-setup--start-services).**

#### Pull Docker images from local mirror

Pull the images:

```shell
docker pull registry.labs.dae.mn/curl:latest
```

<!--  -->

```shell
docker pull registry.labs.dae.mn/ollama:latest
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

Retag to original names for use in docker-compose:

```shell
docker tag registry.labs.dae.mn/curl:latest curlimages/curl:latest
docker tag registry.labs.dae.mn/ollama:latest ollama/ollama:latest
docker tag registry.labs.dae.mn/chroma:latest chromadb/chroma:latest
docker tag registry.labs.dae.mn/python:3.11-slim python:3.11-slim
docker tag registry.labs.dae.mn/promptfoo:latest ghcr.io/promptfoo/promptfoo:latest
```

#### Download models

```shell
docker run --rm -v $(pwd)/workshop/data/models:/data/models curlimages/curl -o /data/models/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf https://files.labs.dae.mn/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf
```

```shell
docker run --rm -v $(pwd)/workshop/data/models:/data/models curlimages/curl -o /data/models/nomic-embed-text-v1.5.Q4_K_M.gguf https://files.labs.dae.mn/nomic-embed-text-v1.5.Q4_K_M.gguf
```

---

## 1. Setup & start services

**Goal:** Start the services from the previous workshop — ready to evaluate.

### Navigate to the workshop directory

The `workshop/` directory contains the Docker Compose file, Modelfiles, and Python scripts from the previous workshop:

```shell
cd ./workshop
```

### Install dependencies and start services

Start the Docker services:

```shell
docker compose up
```

> [!NOTE]  
> The `python` services use Docker profiles so they only run on demand — they won't start with `docker compose up`.

Verify all services are running:

```shell
docker compose ps
```

> [!TIP]  
> In Visual Studio Code, you can open a new terminal via Terminal → Split Terminal or the + button to run this command while docker compose up runs in the current terminal.

Import models from local files:

```shell
docker compose exec ollama ollama create tinyllama -f /root/workshop/Modelfile.tinyllama
```

```shell
docker compose exec ollama ollama create nomic-embed-text -f /root/workshop/Modelfile.nomic-embed-text
```

Install Python dependencies:

```shell
docker compose run --rm python pip install -r src/requirements.txt
```

Ingest documents and generate embeddings:

```shell
docker compose run --rm python python src/ingest.py
```

> [!NOTE]  
> You should see:
>
> ```text
> Loading documents...
> Loaded 3 documents
> Chunking documents...
> Created X chunks
> ```

```shell
docker compose run --rm python python src/embed.py
```

> [!NOTE]  
> You should see:
>
> ```text
> Loading documents...
> Chunking documents...
> Created X chunks
> Generating embeddings...
> Stored X embeddings in ChromaDB
> Done!
> ```

### Verify everything is working

```shell
docker run --rm --network host curlimages/curl \
  -s -X POST http://localhost:8888/api/generate \
  -H "Content-Type: application/json" \
  -d '{"model": "tinyllama:latest", "prompt": "What are the hardware requirements?", "stream": false}'
```

> [!NOTE]  
> You should get a JSON response with a `"response"` field and a `Sources:` citation.  
> If not, check `docker compose logs rag-bridge`.

---

## 2. Your First Test Suite with Promptfoo

**Goal:** Write your first automated assertions against a local model — replacing manual copypaste testing with a repeatable, scriptable suite.

### What is Promptfoo?

- Industry-standard open-source LLM evaluation framework
- Runs assertions (checks) against model outputs automatically
- Produces a shareable HTML report you can diff over time
- Runs entirely via Docker — no Node.js install required

### Add the Promptfoo service

Add the following service to your `workshop/docker-compose.yaml`:

```yaml
promptfoo:
  image: ghcr.io/promptfoo/promptfoo:latest
  profiles:
    - promptfoo
  network_mode: host
  volumes:
    - .:/app
  working_dir: /app
```

> [!NOTE]
> The `promptfoo` service uses a Docker profile so it only runs on demand — just like the `python` service.
> `network_mode: host` lets Promptfoo reach the RAG bridge on `localhost:8888`.

### Create `workshop/promptfooconfig.yaml`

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

```shell
docker compose run --rm promptfoo eval
```

View the interactive report:

```shell
docker compose run --rm promptfoo view
```

Then open [http://localhost:15500](http://localhost:15500) in your browser.

> [!NOTE] 
> The report shows each test case, the raw model output, and a pass/fail per assertion — this is the foundation everything else builds on.

---

## 3. Metrics That Matter — Faithfulness

**Goal:** Implement a Faithfulness score to automatically detect when your RAG system is making things up.

### What is Faithfulness?

> "Did the model's answer come from the retrieved context, or did it hallucinate?"

A faithful answer only uses information present in the source documents. Promptfoo can check this automatically using an LLM-as-judge pattern — the same model grades its own output against a rubric.

### Add a faithfulness assertion

Replace the `tests:` section in your `workshop/promptfooconfig.yaml` with the following:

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

> [!NOTE]
> The `llm-rubric` provider points at our own RAG endpoint — tinyllama is judging its own output. This works for learning the concept, but in production you'd use a stronger judge model (e.g. GPT-4o or Claude) for more reliable grading.

### Run the eval

```shell
docker compose run --rm promptfoo eval --no-cache
```

> [!NOTE]
> A failure on the "parental leave" test is a _success_ — you've just automatically detected a hallucination. 
> This is what data-driven quality looks like.

---

> [!IMPORTANT]
> Let's take a break.

---

## 4. Metrics That Matter — Answer Relevancy

**Goal:** Implement an Answer Relevancy score to catch responses that don't actually address what was asked.

### What is Answer Relevancy?

> "Did the model answer the question that was actually asked?"

A model can be faithful (not hallucinating) but still answer a different question. Relevancy catches this second failure mode.

### Configure an embedding provider

The `answer-relevance` assertion needs an embedding model to compute similarity scores. Add a `defaultTest` section to the top level of your `workshop/promptfooconfig.yaml` (after `prompts:`):

```yaml
defaultTest:
  options:
    provider:
      embedding:
        id: http
        config:
          url: http://localhost:11434/api/embeddings
          method: POST
          body:
            model: nomic-embed-text
            prompt: "{{prompt}}"
          responseParser: json.embedding
```

### Add relevancy assertions

Replace the `tests:` section with:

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

```shell
docker compose run --rm promptfoo eval --no-cache
docker compose run --rm promptfoo view
```

> [!TIP] 
> The interactive report shows each assertion result, raw model output, and numeric scores side by side — 
> this is the artefact you'd share with a stakeholder to justify a model choice.

---

## 5. Performance Benchmarking

**Goal:** Run a side-by-side comparison of two prompt strategies against the same model — with hard data, not gut feeling.

> [!NOTE]
> In production, you'd typically compare different models (e.g. GPT-4o vs. Claude vs. a local model). Here we compare **prompt strategies** against the same model — this is actually more representative of day-to-day work, since teams tune prompts far more often than they swap models.

### Add a second provider with a different prompt

Promptfoo lets you define multiple providers that hit the same model but with different prompts. Update the `providers` section of your `workshop/promptfooconfig.yaml`:

```yaml
providers:
  - id: http
    label: concise-prompt
    config:
      url: http://localhost:8888/api/generate
      method: POST
      body:
        model: tinyllama:latest
        prompt: "Answer briefly in 1-2 sentences: {{prompt}}"
        stream: false
      responseParser: json.response

  - id: http
    label: detailed-prompt
    config:
      url: http://localhost:8888/api/generate
      method: POST
      body:
        model: tinyllama:latest
        prompt: "Give a thorough, detailed answer with examples where possible: {{prompt}}"
        stream: false
      responseParser: json.response
```

### Add latency and quality assertions

Replace the `tests:` section with:

```yaml
tests:
  - description: Hardware question — fast and accurate
    vars:
      prompt: "What are the hardware requirements?"
    assert:
      - type: icontains
        value: "RAM"
      - type: latency
        threshold: 10000 # 10 seconds max

  - description: Security question — complete and relevant
    vars:
      prompt: "What is the security policy for passwords?"
    assert:
      - type: icontains
        value: "password"
      - type: latency
        threshold: 10000
```

### Run the comparison

```shell
docker compose run --rm promptfoo eval --no-cache
docker compose run --rm promptfoo view
```

> [!TIP]
> Use the **comparison view** in the report to see each provider's pass rate, average latency, and output length side by side. 
> Notice how the concise prompt is faster but may miss assertions, while the detailed prompt is slower but more thorough. 
> This is the data you need to justify a prompt strategy to a stakeholder — not "it felt better" but "the detailed prompt 
> has 20% higher pass rate at the cost of 2s extra latency."

---

## 6. The Feedback Loop & Cleanup

**Goal:** Wire evaluations into a repeatable local dev workflow and understand the path to CI/CD integration.

### Save results as a baseline

Export your current results so future runs can be compared against them:

```shell
docker compose run --rm promptfoo eval --no-cache --output /app/results-baseline.json
```

> [!NOTE] 
The output file is written to the `workshop/` directory on your host via the volume mount. 
> Check this file into git — when you update a prompt or switch models, run the eval again and diff the output to see what regressed and what improved.

### The path to CI

> [!NOTE]
> CI integration is outside the scope of this workshop, but here's the key idea: the `docker compose run --rm promptfoo eval` command you've been running locally is the same command you'd add to a CI pipeline. Because everything runs in Docker, there's nothing extra to install — it works the same in GitHub Actions, GitLab CI, or any other runner.

### Cleanup

Stop all running containers, remove volumes, and remove images built by the project:

```shell
docker compose down -v --rmi local
```

Verify everything is stopped:

```shell
docker compose ps -a
```

---

## 🎉 Congratulations

You've moved from vibes-based AI development to verified, data-driven performance.

**What we built:**

- ✅ Full local AI stack (Ollama + ChromaDB + RAG bridge) running entirely in Docker
- ✅ Automated test suite with Promptfoo — no local runtimes required
- ✅ Faithfulness scoring to detect RAG hallucinations automatically
- ✅ Answer relevancy metrics to catch off-topic responses
- ✅ Side-by-side latency & accuracy benchmarks across prompt strategies
- ✅ A repeatable evaluation workflow with a baseline you can track over time

**Where to go next:**

| Topic                 | Tool / Approach                               |
| --------------------- | --------------------------------------------- |
| CI/CD integration     | `promptfoo eval --ci` in any CI runner        |
| Custom judge prompts  | Promptfoo `llm-rubric` with your own criteria |
| Dataset-scale testing | Load test cases from CSV / JSONL              |
| Production monitoring | LangSmith, Langfuse, or Helicone              |
| Regression dashboards | Promptfoo `--output` + version control        |

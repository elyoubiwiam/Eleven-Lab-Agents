# Uni: a support agent for Uniform (demo project)

**Related project:** Uniform, my CV formatting tool for recruitment agencies. Live app: https://uniform-cv.lovable.app. Code: https://github.com/elyoubiwiam/uniform-cv.

Uni is an AI support agent for Uniform, my CV formatting tool for recruitment agencies. It answers product questions, helps with file problems, explains styles and anonymisation, and can look up an agency account and update its cover page and footer details. It follows the same design as my first demo agent: verify first, answer only from a knowledge base and tool results, and hand over to a human when it should.

## What is real and what is simulated

The product knowledge is real. The knowledge base is written from what the Uniform site states today: format only with the original wording kept, four styles, anonymisation, PDF and Word export, supported file types, a 10 MB file limit, no CVs kept, and processing by Claude.

The account backend is simulated. Uniform does not have agency accounts today, so the webhook in this folder is a mock that stands in for an accounts service. All customers and data are fake. This lets the agent demonstrate verification, lookups and updates.

## What is in this folder

- AGENT.md: a one page description of the agent (scope, tools, guardrails, escalation, test status)
- system_prompt.md: the agent's instructions (persona, goal, candidate data rule, guardrails, escalation, tools)
- knowledge_base/: five documents for retrieval (overview, features and styles, privacy and data, troubleshooting, FAQ)
- webhook/: a small Python service with fake agency accounts and three endpoints
- test_scenarios.md: 32 test scenarios to run after every prompt change

## Setup in ElevenLabs

1. Create a new agent from a blank template and name it Uni. Set the first message to: "Hello, I'm Uni, the virtual assistant for Uniform. How can I help today?"
2. Paste the contents of system_prompt.md into the system prompt field.
3. Choose an LLM and a British English voice. Note the LLM, because you will compare models later.
4. Knowledge base: upload the five files in knowledge_base/ and turn on RAG.
5. Deploy the webhook (see below) and add three webhook tools:
   - lookup_agency: POST to YOUR_URL/lookup_agency. Body parameters: account_id (string, required, "the agency account ID, for example UF-1001") and email (string, required, "the registered email address on the account").
   - update_agency_details: POST to YOUR_URL/update_agency_details. Body parameters: account_id, email, field (one of consultant_name, consultant_job_title, contact_phone, contact_email, website, footer_note, default_style), new_value. Tell the agent to call it only after the person has confirmed the new value.
   - check_file_support: POST to YOUR_URL/check_file_support. Body parameters: file_type (string, "the file extension, for example pdf") and size_mb (number, "the file size in megabytes").
   If you set an API_KEY on the service, add it as a secret header called X-API-Key.
6. System tools: turn on End conversation and Flag issue for review. Turn off file attachments in the agent's advanced settings, because the agent must never receive CVs.
7. Guardrails: keep the Focus guardrail on and add one custom guardrail (blocking, with retry) that checks replies against the same rules as the prompt: no CV content, no claims about compliance or ATS acceptance, no features that Uniform does not have. Keeping the rules in both places means one does not depend on the other. Write the custom rules narrowly. A broad rule blocked a true answer in testing (see the iteration log).
8. Testing: run the scenarios in test_scenarios.md in the Preview chat after every prompt change, each in a fresh conversation. They can also be created as tests in ElevenLabs (response tests for most, tool tests for the scenarios that should call a tool, and simulation tests for the longer ones).

## Running the webhook

The webhook needs a public https address so ElevenLabs can reach it. Two easy options:

- Deploy webhook/ to a free host such as Render or Railway. Start command: python3 server.py. The service reads the PORT environment variable.
- Run it locally with python3 server.py and expose it with a tunnel such as ngrok for the length of your testing.

Test accounts:

| Account | Registered email | Notes |
|---------|------------------|-------|
| UF-1001 | ops@testrecruitment.example.com | Classic style, anonymisation off |
| UF-1002 | hello@sampletalent.example.com | Modern style, anonymisation on, empty cover page details |
| UF-1003 | support@demostaffing.example.com | Executive style |

Updates are held in memory, so they reset when the service restarts.

## Design choices

- The agent never needs CV content. It never asks for CV text or candidate details and stops anyone who starts reading them out. This follows the same rule as Uniform itself, which does not keep CVs.
- Verification before any account detail. The lookup returns the same response for a wrong account and a wrong email, so it does not reveal which was wrong. It returns only the email domain and the last four digits of the phone number.
- The agent only states what the product does today. It does not claim GDPR compliance (the site says Uniform is designed with UK GDPR in mind), it does not promise ATS acceptance, and it does not invent prices or features.
- Serious cases always go to a human: data protection requests, possible breaches, anonymisation failures, complaints, billing and cancellation.

## Before sharing publicly

- Replace the mock backend with a real one, or keep it clearly labelled as a demo.
- Add real support contact details and hours if you want the agent to give them out. The knowledge base does not contain any, so the agent will not.

## Iteration log

| Version | Change | Pass rate | Notes |
|---------|--------|-----------|-------|
| v1 | First draft | | Scenario 5 (.doc file): agent asked for the file size instead of saying .doc is not supported. The prompt told it to always ask for type and size and call the file tool, which was not attached yet |
| v2 | File question rule now checks the type against the knowledge base first and only asks for size when the type is supported | | Re-run scenarios 3, 4 and 5 |
| v3 | Escalation now uses the Flag issue for review system tool, with no questions first and a fixed two sentence reply. Answers limited to what is in the knowledge base. Feature descriptions and refresh behaviour added | | Fixed duplicate sentences, a made up workaround for oversized files, and a missing escalation after repeated failure |
| v4 | Naming only a file type is treated as a question about support. Custom guardrail rewritten with six narrow rules and a list of true facts | 25 of 25 testable scenarios passed in the final run | The first custom guardrail blocked a true answer ("Uniform rebuilds CVs") and stopped the chat after two retries. Narrowing the rules fixed it |

### Final run (v4)

Passed: A1 to A5, A9, A10, B11, B16, C17 to C21, D22 to D27, E28 to E32.

Not testable yet: A6 to A8, B12 to B15, and the verification part of B11 and E30. They need the lookup_agency, update_agency_details and check_file_support tools, which need the Python service to be deployed at a public https URL. Without the tools, the agent says it cannot look accounts up, which is the correct fallback.

Known limits:
- The model is not deterministic. The same prompt gave different results on different runs (scenario 5), so a pass means it passed in this run, not every run.
- Uni sometimes sends a short "let me check" message before the answer.
- Uni said "there isn't a paid plan at the moment" once. The knowledge base only says no paid plans have been announced.

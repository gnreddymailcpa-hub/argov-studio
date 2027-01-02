# Stage 85H — Studio planner receipts

The configured route remains `gpt-5.4-mini`. The signed planning receipt carries that alias in `configured_model` and the provider response name in `model`. Accept exactly the alias or `gpt-5.4-mini-2026-03-17`. Review any future snapshot explicitly on both branches. The gateway's actual response remains unverified until an authorized call.

Evaluation results preserve both identities. Release checks match provider_model to the completed planner audit alongside the usage and receipt IDs. The billing route, profile fingerprint, price and attempt limits stay unchanged. A rejected response can still consume a paid attempt. Never retry it automatically. Import before any evaluation records exist.

Run tests/evaluation85f.py and tests/evaluation85f_ui.py in the isolated Stage 85F harness with simulated provider responses. Confirm alias and snapshot release, rejection of other names, tampered audit refusal and separate display of both identities. Keep evaluation and live execution disabled.

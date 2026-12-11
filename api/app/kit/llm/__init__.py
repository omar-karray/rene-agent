"""The provider platform (ADR-121): providers and models as data, keys encrypted and write-only, a probe that
verifies a model, and the needs each graph declares.

- `catalog`: what a provider and a model are, as plain values (no database, no network);
- `secrets`: AES-GCM sealing of a provider's key under the master key `SECRETS_KEY`, and its rotation;
- `environment`: the providers `.env` defines, as catalog entries (imported once, read-only in the console);
- `configs`: the catalog turned into the router's provider configurations (`core.llm.ProviderSource`);
- `store`: the catalog's port and its SQL store;
- `needs`: what each graph needs from a model (tools, JSON), declared by the host in one call;
- `probe`: the verification of one model on a fixed, invented prompt;
- `model_file`: the catalog's portable form (`config/models.yaml`), export and import;
- `discovery`: the ids a provider serves (`GET {base}/models`) and the windows it reports;
- `windows`: each model's window from its provider, at entry and at « Test » (never the PO's own).
"""

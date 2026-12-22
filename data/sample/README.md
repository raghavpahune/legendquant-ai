# Sample market data

`lqdemo_daily.csv` is a fictional daily series for symbol `LQDEMO` on exchange `SAMPLE`.

It is not an NSE or BSE listing, not a licensed feed, and not a record of traded prices. The paper-trading slice uses it to prove that indicators, risk checks, fills, costs, and the journal run on stored numbers. The resulting loss is a property of this fixture.

## Integrity Verification

`lqdemo_daily.csv` is frozen for deterministic test reproducibility. Its SHA-256 checksum is recorded in [`lqdemo_daily.csv.sha256`](lqdemo_daily.csv.sha256):

```text
F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09
```

Verify locally without modifying the dataset:

- **Windows PowerShell:**
  ```powershell
  (Get-FileHash -Algorithm SHA256 data\sample\lqdemo_daily.csv).Hash
  ```
- **POSIX / GNU coreutils:**
  ```bash
  (cd data/sample && sha256sum -c lqdemo_daily.csv.sha256)
  ```


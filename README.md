# Cloudflare Web Analytics CLI (`cf-web-cli`)

A fast, lightweight CLI tool specifically built to pull consumer-facing blog analytics from Cloudflare's GraphQL API for data analysis.

It filters out infrastructure noise (bandwidth, TLS versions, raw HTTP status codes, static `.js`/`.css`/image assets) to focus exclusively on **reader engagement & traffic growth**.

---

## Features

- **Consumer-Focused Metrics**:
  - **Top Articles & Pages (`posts`)**: Article path, unique readers (visits), pageview counts.
  - **Traffic Sources (`referrers`)**: Domain referrers driving traffic (Google, X/Twitter, Hacker News, Reddit).
  - **Reader Geography (`countries`)**: Audience distribution by country.
  - **Daily Trends (`trends`)**: Reader and pageview trends day-by-day.
  - **Dashboard Summary (`summary`)**: At-a-glance high-level overview.
  - **Data Export (`export`)**: Save analytics directly to CSV or JSON for Pandas, DuckDB, or Excel.
- **Noise Reduction**: Automatically filters out static web assets (`.png`, `.js`, `.css`, `.woff2`, etc.) to count true article pageviews.
- **Multiple Output Formats**: ASCII Table, JSON, CSV, and JSONL.
- **Zero External Dependencies**: Pure Python 3 standard library.

---

## Setup & Configuration

### Environment Variables

Set your Cloudflare credentials as environment variables in your shell (`~/.bashrc` or `~/.zshrc`):

```bash
export CF_ZONE_ID="your_cloudflare_zone_id"
export CF_API_TOKEN="your_cloudflare_api_token"
```

Or pass them explicitly as flags: `--zone` (`-z`) and `--token` (`-t`).

---

## Usage

You can run `./cf-web-cli` directly from this directory.

### 1. View Top Articles & Pages
```bash
./cf-web-cli posts --days 7 --limit 20
```

### 2. View Traffic Sources (Referrers)
```bash
./cf-web-cli referrers -d 14
```

### 3. View Reader Countries
```bash
./cf-web-cli countries -d 30
```

### 4. View Daily Trends
```bash
./cf-web-cli trends -d 7
```

### 5. High-Level Summary Dashboard
```bash
./cf-web-cli summary -d 7
```

### 6. Export to CSV for Later Analysis (Pandas, DuckDB, Excel)
```bash
# Export top posts as CSV
./cf-web-cli posts -d 30 -f csv -o top_posts.csv

# Export referrers as JSON
./cf-web-cli referrers -d 30 -f json -o referrers.json
```

---

## Command Flags & Options

All commands support the following flags:

| Flag | Short | Default | Description |
|------|-------|---------|-------------|
| `--days` | `-d` | `7` | Past number of days to analyze |
| `--limit` | `-l` | `50` | Maximum results to return |
| `--format` | `-f` | `table` | Output format: `table`, `json`, `csv`, `jsonl` |
| `--output` | `-o` | None | File path to write results directly |
| `--zone` | `-z` | `$CF_ZONE_ID` | Cloudflare Zone ID |
| `--token` | `-t` | `$CF_API_TOKEN` | Cloudflare API Token |

#!/usr/bin/env python3
"""
cf-web-cli - Cloudflare Consumer Web Analytics CLI
Focuses on consumer/reader metrics: unique visitors, pageviews, top content, traffic referrers, and reader geography.
"""

import sys
import os
import json
import csv
import argparse
from datetime import datetime, timedelta, timezone
import urllib.request
import urllib.error

# Extensions to exclude when counting consumer pageviews
STATIC_ASSET_EXTENSIONS = (
    ".js", ".css", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg",
    ".woff", ".woff2", ".ttf", ".eot", ".map", ".json", ".xml", ".txt", ".webp"
)

GRAPHQL_URL = "https://api.cloudflare.com/client/v4/graphql"


def get_credentials(args):
    zone_id = args.zone or os.getenv("CF_ZONE_ID")
    token = args.token or os.getenv("CF_API_TOKEN")
    
    if not token:
        sys.stderr.write("Error: Cloudflare API token is required. Set CF_API_TOKEN env var or use --token.\n")
        sys.exit(1)
    if not zone_id:
        sys.stderr.write("Error: Cloudflare Zone ID is required. Set CF_ZONE_ID env var or use --zone.\n")
        sys.exit(1)
        
    return zone_id, token


def format_iso_dates(days):
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)
    end_str = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    start_str = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    return start_str, end_str


def run_graphql_query(zone_id, token, query, variables):
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "cf-web-cli/1.0"
    }

    req = urllib.request.Request(GRAPHQL_URL, data=payload, headers=headers, method="POST")
    
    try:
        with urllib.request.urlopen(req) as resp:
            body = resp.read().decode("utf-8")
            data = json.loads(body)
            
            if "errors" in data and data["errors"]:
                sys.stderr.write(f"Cloudflare GraphQL API Error:\n{json.dumps(data['errors'], indent=2)}\n")
                sys.exit(1)
                
            return data.get("data", {})
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        sys.stderr.write(f"HTTP Error {e.code}: {err_body}\n")
        sys.exit(1)
    except urllib.error.URLError as e:
        sys.stderr.write(f"Network Error: {e.reason}\n")
        sys.exit(1)


def fetch_posts(zone_id, token, start, end, limit, exclude_assets=True):
    query = """
    query($zoneTag: string, $start: string, $end: string, $limit: int) {
      viewer {
        zones(filter: { zoneTag: $zoneTag }) {
          httpRequestsAdaptiveGroups(
            filter: {
              datetime_geq: $start,
              datetime_lt: $end,
              requestSource: "eyeball"
            },
            limit: $limit,
            orderBy: [sum_visits_DESC]
          ) {
            count
            sum { visits }
            dimensions {
              clientRequestPath
              clientRequestHTTPHost
            }
          }
        }
      }
    }
    """
    
    # Request a larger batch if excluding assets client-side, or filter
    fetch_limit = limit * 3 if exclude_assets else limit
    var_limit = min(fetch_limit, 10000)
    
    res = run_graphql_query(zone_id, token, query, {"zoneTag": zone_id, "start": start, "end": end, "limit": var_limit})
    groups = res.get("viewer", {}).get("zones", [{}])[0].get("httpRequestsAdaptiveGroups", [])
    
    results = []
    for g in groups:
        path = g.get("dimensions", {}).get("clientRequestPath", "")
        host = g.get("dimensions", {}).get("clientRequestHTTPHost", "")
        
        if exclude_assets:
            path_lower = path.split("?")[0].lower()
            if any(path_lower.endswith(ext) for ext in STATIC_ASSET_EXTENSIONS):
                continue
                
        results.append({
            "host": host,
            "path": path,
            "readers": g.get("sum", {}).get("visits", 0),
            "pageviews": g.get("count", 0)
        })
        
        if len(results) >= limit:
            break
            
    return results


def fetch_referrers(zone_id, token, start, end, limit):
    query = """
    query($zoneTag: string, $start: string, $end: string, $limit: int) {
      viewer {
        zones(filter: { zoneTag: $zoneTag }) {
          httpRequestsAdaptiveGroups(
            filter: {
              datetime_geq: $start,
              datetime_lt: $end,
              requestSource: "eyeball"
            },
            limit: $limit,
            orderBy: [sum_visits_DESC]
          ) {
            count
            sum { visits }
            dimensions {
              clientRefererHost
            }
          }
        }
      }
    }
    """
    res = run_graphql_query(zone_id, token, query, {"zoneTag": zone_id, "start": start, "end": end, "limit": limit})
    groups = res.get("viewer", {}).get("zones", [{}])[0].get("httpRequestsAdaptiveGroups", [])
    
    results = []
    for g in groups:
        ref = g.get("dimensions", {}).get("clientRefererHost", "") or "(Direct / None)"
        results.append({
            "referrer": ref,
            "readers": g.get("sum", {}).get("visits", 0),
            "pageviews": g.get("count", 0)
        })
    return results


def fetch_countries(zone_id, token, start, end, limit):
    query = """
    query($zoneTag: string, $start: string, $end: string, $limit: int) {
      viewer {
        zones(filter: { zoneTag: $zoneTag }) {
          httpRequestsAdaptiveGroups(
            filter: {
              datetime_geq: $start,
              datetime_lt: $end,
              requestSource: "eyeball"
            },
            limit: $limit,
            orderBy: [sum_visits_DESC]
          ) {
            count
            sum { visits }
            dimensions {
              clientCountryName
            }
          }
        }
      }
    }
    """
    res = run_graphql_query(zone_id, token, query, {"zoneTag": zone_id, "start": start, "end": end, "limit": limit})
    groups = res.get("viewer", {}).get("zones", [{}])[0].get("httpRequestsAdaptiveGroups", [])
    
    results = []
    for g in groups:
        country = g.get("dimensions", {}).get("clientCountryName", "") or "Unknown"
        results.append({
            "country": country,
            "readers": g.get("sum", {}).get("visits", 0),
            "pageviews": g.get("count", 0)
        })
    return results


def fetch_trends(zone_id, token, start, end):
    query = """
    query($zoneTag: string, $start: string, $end: string) {
      viewer {
        zones(filter: { zoneTag: $zoneTag }) {
          httpRequestsAdaptiveGroups(
            filter: {
              datetime_geq: $start,
              datetime_lt: $end,
              requestSource: "eyeball"
            },
            limit: 1000,
            orderBy: [date_ASC]
          ) {
            count
            sum { visits }
            dimensions {
              date
            }
          }
        }
      }
    }
    """
    res = run_graphql_query(zone_id, token, query, {"zoneTag": zone_id, "start": start, "end": end})
    groups = res.get("viewer", {}).get("zones", [{}])[0].get("httpRequestsAdaptiveGroups", [])
    
    daily = {}
    for g in groups:
        d = g.get("dimensions", {}).get("date", "")
        if not d:
            continue
        if d not in daily:
            daily[d] = {"date": d, "readers": 0, "pageviews": 0}
        daily[d]["readers"] += g.get("sum", {}).get("visits", 0)
        daily[d]["pageviews"] += g.get("count", 0)
        
    sorted_days = sorted(daily.values(), key=lambda x: x["date"])
    return sorted_days


def print_table(headers, rows):
    if not rows:
        print("No data available.")
        return

    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(val)))

    header_str = " | ".join(f"{str(headers[i]):<{col_widths[i]}}" for i in range(len(headers)))
    divider = "-+-".join("-" * col_widths[i] for i in range(len(headers)))

    print(header_str)
    print(divider)
    for row in rows:
        print(" | ".join(f"{str(row[i]):<{col_widths[i]}}" for i in range(len(row))))


def output_data(data, headers, format_type, output_file=None):
    output_str = ""
    
    if format_type == "json":
        output_str = json.dumps(data, indent=2)
    elif format_type == "jsonl":
        output_str = "\n".join(json.dumps(row) for row in data)
    elif format_type == "csv":
        import io
        out = io.StringIO()
        if data:
            writer = csv.DictWriter(out, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
        output_str = out.getvalue()
    else:  # table
        if output_file:
            import io
            out = io.StringIO()
            # Redirect stdout to capture table output
            old_stdout = sys.stdout
            sys.stdout = out
            rows = [[row[k] for k in row.keys()] for row in data]
            print_table(headers, rows)
            sys.stdout = old_stdout
            output_str = out.getvalue()
        else:
            rows = [[row[k] for k in row.keys()] for row in data]
            print_table(headers, rows)
            return

    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(output_str)
        print(f"Data saved to {output_file}")
    else:
        print(output_str)


def main():
    parser = argparse.ArgumentParser(
        description="Cloudflare Consumer Web Analytics CLI — Pull blog reader analytics for analysis."
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Subcommand to execute")
    
    # Common arguments helper
    def add_common_args(p):
        p.add_argument("-d", "--days", type=int, default=7, help="Number of past days to query (default: 7)")
        p.add_argument("-l", "--limit", type=int, default=50, help="Max results to fetch (default: 50)")
        p.add_argument("-f", "--format", choices=["table", "json", "csv", "jsonl"], default="table", help="Output format (default: table)")
        p.add_argument("-o", "--output", type=str, help="Save output to specified file")
        p.add_argument("-z", "--zone", type=str, help="Cloudflare Zone ID (or set CF_ZONE_ID env var)")
        p.add_argument("-t", "--token", type=str, help="Cloudflare API Token (or set CF_API_TOKEN env var)")

    # Command: posts
    p_posts = subparsers.add_parser("posts", help="Top read articles & paths")
    add_common_args(p_posts)
    p_posts.add_argument("--include-assets", action="store_true", help="Include static assets (.css, .js, images)")

    # Command: referrers
    p_ref = subparsers.add_parser("referrers", help="Top traffic sources / referrers")
    add_common_args(p_ref)

    # Command: countries
    p_country = subparsers.add_parser("countries", help="Top reader locations by country")
    add_common_args(p_country)

    # Command: trends
    p_trends = subparsers.add_parser("trends", help="Daily reader trends over time")
    add_common_args(p_trends)

    # Command: summary
    p_sum = subparsers.add_parser("summary", help="Consumer metrics dashboard summary")
    add_common_args(p_sum)

    # Command: export
    p_exp = subparsers.add_parser("export", help="Export full reader analytics dataset to file")
    add_common_args(p_exp)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    zone_id, token = get_credentials(args)
    start, end = format_iso_dates(args.days)

    if args.command == "posts":
        data = fetch_posts(zone_id, token, start, end, args.limit, exclude_assets=not args.include_assets)
        headers = ["Host", "Article Path", "Unique Readers", "Pageviews"]
        output_data(data, headers, args.format, args.output)

    elif args.command == "referrers":
        data = fetch_referrers(zone_id, token, start, end, args.limit)
        headers = ["Traffic Source / Referrer", "Unique Readers", "Pageviews"]
        output_data(data, headers, args.format, args.output)

    elif args.command == "countries":
        data = fetch_countries(zone_id, token, start, end, args.limit)
        headers = ["Country", "Unique Readers", "Pageviews"]
        output_data(data, headers, args.format, args.output)

    elif args.command == "trends":
        data = fetch_trends(zone_id, token, start, end)
        headers = ["Date", "Unique Readers", "Pageviews"]
        output_data(data, headers, args.format, args.output)

    elif args.command == "summary":
        print(f"=== Blog Reader Analytics Summary (Past {args.days} Days) ===")
        
        trends = fetch_trends(zone_id, token, start, end)
        total_readers = sum(t["readers"] for t in trends)
        total_pageviews = sum(t["pageviews"] for t in trends)
        
        print(f"Total Unique Readers : {total_readers:,}")
        print(f"Total Pageviews      : {total_pageviews:,}\n")
        
        print(f"--- Top 5 Articles ---")
        posts = fetch_posts(zone_id, token, start, end, limit=5, exclude_assets=True)
        print_table(["Article Path", "Readers", "Pageviews"], [[p["path"], p["readers"], p["pageviews"]] for p in posts])
        
        print(f"\n--- Top 5 Traffic Sources ---")
        referrers = fetch_referrers(zone_id, token, start, end, limit=5)
        print_table(["Referrer Host", "Readers", "Pageviews"], [[r["referrer"], r["readers"], r["pageviews"]] for r in referrers])

        print(f"\n--- Top 5 Countries ---")
        countries = fetch_countries(zone_id, token, start, end, limit=5)
        print_table(["Country", "Readers", "Pageviews"], [[c["country"], c["readers"], c["pageviews"]] for c in countries])

    elif args.command == "export":
        # Export default to csv or json if specified
        out_fmt = args.format if args.format != "table" else "csv"
        out_file = args.output or f"blog_analytics_{datetime.now().strftime('%Y%m%d')}.{out_fmt}"
        
        data = fetch_posts(zone_id, token, start, end, args.limit, exclude_assets=True)
        headers = ["Host", "Path", "Readers", "Pageviews"]
        output_data(data, headers, out_fmt, out_file)


if __name__ == "__main__":
    main()

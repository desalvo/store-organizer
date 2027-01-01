"""One public read per catalogue, only when requested. No accounts, writes or inventory data."""
from concurrent.futures import ThreadPoolExecutor

from app import company_web, market_scan

PART = "32013-003500-100-RS"


def probe(key):
    parsed = market_scan.identifier(PART, key)
    url = market_scan.search_url(key, parsed)
    if parsed != {"type":"pn", "value":PART} or PART not in url:
        raise ValueError(f"{key} did not preserve the part number")
    try:
        results = market_scan.search(key, url, PART)
    except company_web.ERRORS as exc:
        # Remote availability is observational. Do not copy responses into runner logs.
        outcome = f"manual search required ({type(exc).__name__})"
    else:
        matches = sum(PART.casefold() in title.casefold() for title in results.values())
        outcome = f"{len(results)} candidates, {matches} titles containing PN"
        if not results:
            outcome = "no usable result, open catalogue in browser"
    return f"Reader PN | {key} | accepted | {outcome}"


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        for report in pool.map(probe, [*market_scan.SHOPS, "amazon"]):
            print(report, flush=True)

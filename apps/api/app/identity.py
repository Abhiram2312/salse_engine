import re
from urllib.parse import quote, urlparse

from app.research.fetch import FetchError, fetch_json, hostname, normalize_url
from app.research.gateway import fetch_page_for, search_web_for
from app.research.search import looks_like_company_site, query_tokens
from app.schemas import CompanyCandidate, ResolvedCompany


URL_HINT = re.compile(r"^(https?://)?([a-z0-9-]+\.)+[a-z]{2,}(/.*)?$", re.IGNORECASE)


class IdentityError(RuntimeError):
    pass


def looks_like_url(query: str) -> bool:
    value = query.strip()
    if " " in value:
        return False
    return bool(URL_HINT.match(value))


def _brand_from_host(website: str) -> str:
    host = hostname(website)
    slug = host.split(".")[0]
    if slug in {"www", "portal"} and "." in host:
        slug = host.split(".")[1]
    return slug[:1].upper() + slug[1:] if slug else host


def clean_company_name(raw_name: str, query: str, website: str) -> str:
    host = hostname(website)
    brand = _brand_from_host(website)
    query_value = query.strip()
    if looks_like_url(query_value) or "://" in query_value:
        tokens = [brand.lower()]
    else:
        tokens = [token for token in query_tokens(query_value) if token not in {"https", "http", "www"}]
    candidates = [part.strip() for part in re.split(r"[|\-–:]", raw_name) if part.strip()]
    if tokens:
        token_brand = tokens[0]
        full = " ".join(tokens)
        for part in candidates:
            if part.lower() in {token_brand, full, brand.lower()}:
                return part
        for part in candidates:
            slug = re.sub(r"[^a-z0-9]", "", part.lower())
            if 3 <= len(slug) <= 24 and brand.lower().endswith(slug) and slug != brand.lower():
                return part
        if token_brand in host or brand.lower() in host:
            return brand
        for part in candidates:
            if token_brand in part.lower() and len(part) <= 40:
                return part
    if brand.lower() in (raw_name or "").lower():
        return brand
    if raw_name and len(raw_name) <= 40:
        return raw_name.strip()
    return brand


def page_mentions_query(title: str, text: str, url: str, query: str) -> bool:
    tokens = query_tokens(query)
    if not tokens:
        return False
    haystack = f"{title} {text[:4000]} {url}".lower()
    return tokens[0] in haystack


def _candidate_from_result(result: dict, query: str) -> CompanyCandidate | None:
    url = result.get("url") or ""
    if not url or not looks_like_company_site(url):
        return None
    try:
        website = normalize_url(url)
    except FetchError:
        return None
    host = hostname(website)
    title = result.get("title") or host
    snippet = result.get("snippet") or ""
    tokens = query_tokens(query)
    haystack = f"{title} {snippet} {host}".lower()
    if not tokens or tokens[0] not in haystack:
        return None
    score = 0.45
    score += 0.12 * sum(1 for token in tokens if token in haystack)
    if host.endswith(".in") or "india" in haystack:
        score += 0.1
    if any(token in host for token in tokens):
        score += 0.25
    preview_hosts = (
        "vercel.app",
        "netlify.app",
        "github.io",
        "web.app",
        "herokuapp.com",
        "infinityfreeapp.com",
        "pages.dev",
    )
    careers_hosts = (
        "darwinbox.in",
        "greenhouse.io",
        "lever.co",
        "myworkdayjobs.com",
        "workday.com",
        "naukri.com",
        "indeed.com",
        "glassdoor.com",
        "glassdoor.co.in",
        "zohorecruit.com",
        "freshteam.com",
        "keka.com",
        "bamboohr.com",
        "smartrecruiters.com",
    )
    if any(host == item or host.endswith("." + item) for item in preview_hosts):
        score -= 0.3
    if any(host == item or host.endswith("." + item) for item in careers_hosts):
        score -= 0.35
    if host.endswith(".in") and any(host == item or host.endswith("." + item) for item in careers_hosts):
        score -= 0.1
    return CompanyCandidate(
        name=clean_company_name(title, query, website),
        website=f"{urlparse(website).scheme}://{urlparse(website).netloc}",
        snippet=snippet,
        source_url=result.get("url") or website,
        score=round(min(max(score, 0.1), 0.99), 2),
    )


def resolve_from_url(query: str, expected_name: str | None = None) -> ResolvedCompany:
    website = normalize_url(query)
    page = fetch_page_for("identity", website, "company_website")
    if expected_name and not page_mentions_query(page.title, page.text, page.url, expected_name):
        raise IdentityError(
            f"The website {website} does not appear to belong to {expected_name}."
        )
    name = clean_company_name(page.title, expected_name or query, page.url)
    india_relevance = (
        "Website uses an India domain or mentions India."
        if hostname(page.url).endswith(".in") or "india" in page.text.lower()
        else "India presence is not yet confirmed from the homepage."
    )
    return ResolvedCompany(
        name=name,
        website=f"{urlparse(page.url).scheme}://{urlparse(page.url).netloc}",
        input_query=query,
        identity_source_url=page.url,
        india_relevance=india_relevance,
    )


def _wikidata_candidates(query: str) -> list[CompanyCandidate]:
    tokens = query_tokens(query)
    search_term = tokens[0] if tokens else query
    url = (
        "https://www.wikidata.org/w/api.php?action=wbsearchentities"
        f"&search={quote(search_term)}&language=en&limit=5&format=json"
    )
    try:
        payload = fetch_json(url)
    except FetchError:
        return []

    candidates: list[CompanyCandidate] = []
    for item in payload.get("search") or []:
        entity_id = item.get("id")
        label = item.get("label") or ""
        description = item.get("description") or ""
        haystack = f"{label} {description}".lower()
        if tokens and tokens[0] not in haystack:
            continue
        if not entity_id:
            continue
        try:
            entity = fetch_json(f"https://www.wikidata.org/wiki/Special:EntityData/{entity_id}.json")
        except FetchError:
            continue
        claims = (
            entity.get("entities", {})
            .get(entity_id, {})
            .get("claims", {})
            .get("P856", [])
        )
        website = None
        for claim in claims:
            value = (
                claim.get("mainsnak", {})
                .get("datavalue", {})
                .get("value")
            )
            if isinstance(value, str) and value.startswith("http"):
                website = value
                break
        if not website:
            continue
        candidates.append(
            CompanyCandidate(
                name=label or search_term,
                website=website,
                snippet=description,
                source_url=f"https://www.wikidata.org/wiki/{entity_id}",
                score=0.9,
            )
        )
    return candidates


def _guessed_domain_candidates(query: str) -> list[CompanyCandidate]:
    tokens = query_tokens(query)
    if not tokens:
        return []
    slugs = [tokens[0], "".join(tokens)]
    urls: list[str] = []
    for slug in slugs:
        for suffix in (".com", ".in", ".ai"):
            urls.append(f"https://www.{slug}{suffix}")
            urls.append(f"https://{slug}{suffix}")

    candidates: list[CompanyCandidate] = []
    seen: set[str] = set()
    for url in urls:
        host = hostname(url)
        if host in seen:
            continue
        seen.add(host)
        try:
            page = fetch_page_for("identity", url, "company_website")
        except FetchError:
            continue
        if not page_mentions_query(page.title, page.text, page.url, query):
            continue
        candidates.append(
            CompanyCandidate(
                name=clean_company_name(page.title, query, page.url),
                website=f"{urlparse(page.url).scheme}://{urlparse(page.url).netloc}",
                snippet="Verified by fetching the public homepage and matching the company name.",
                source_url=page.url,
                score=0.86,
            )
        )
    return candidates


def find_candidates(query: str) -> list[CompanyCandidate]:
    results = search_web_for("identity", f"{query} official website", max_results=8, must_match=query)
    results += search_web_for("identity", f"{query} company India", max_results=5, must_match=query)
    candidates: list[CompanyCandidate] = []
    seen_hosts: set[str] = set()

    def add(candidate: CompanyCandidate | None) -> None:
        if not candidate or not candidate.website:
            return
        host = hostname(candidate.website)
        if host in seen_hosts:
            return
        seen_hosts.add(host)
        candidates.append(candidate)

    for candidate in _wikidata_candidates(query):
        add(candidate)
    for result in results:
        add(_candidate_from_result(result, query))
    if not candidates:
        for candidate in _guessed_domain_candidates(query):
            add(candidate)

    collapsed: list[CompanyCandidate] = []
    hosts = [hostname(item.website or "") for item in candidates]
    for candidate in candidates:
        host = hostname(candidate.website or "")
        if any(host != other and host.endswith("." + other) for other in hosts):
            continue
        snippet = (candidate.snippet or "").lower()
        if "sign in" in snippet or "log in" in snippet:
            candidate.score = round(max(candidate.score - 0.2, 0.1), 2)
        collapsed.append(candidate)

    collapsed.sort(key=lambda item: item.score, reverse=True)
    return collapsed[:5]


def resolve_company(query: str, selected_website: str | None = None) -> tuple[ResolvedCompany | None, list[CompanyCandidate]]:
    if selected_website:
        return resolve_from_url(selected_website, expected_name=query), []
    if looks_like_url(query):
        return resolve_from_url(query), []

    candidates = find_candidates(query)
    if not candidates:
        raise IdentityError(
            "No company website could be identified from public sources that matched this name."
        )

    verified: list[CompanyCandidate] = []
    for candidate in candidates:
        try:
            resolved = resolve_from_url(candidate.website or candidate.source_url, expected_name=query)
        except (FetchError, IdentityError):
            continue
        verified.append(candidate)
        candidate.snippet = candidate.snippet or resolved.india_relevance

    if not verified:
        raise IdentityError(
            "Search found possible websites, but none could be verified as this company."
        )
    if len(verified) == 1 or (
        verified[0].score >= 0.8 and verified[0].score - verified[1].score >= 0.12
    ):
        chosen = verified[0]
        resolved = resolve_from_url(chosen.website or chosen.source_url, expected_name=query)
        resolved.input_query = query
        resolved.name = clean_company_name(chosen.name or resolved.name, query, resolved.website)
        return resolved, []
    return None, verified

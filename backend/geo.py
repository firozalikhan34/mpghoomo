"""GEO metadata derived from published editorial content only."""
from datetime import date, datetime, timezone
from math import isfinite
from urllib.parse import urlsplit

TRAVEL_FIELDS = (
    ("opening_hours", "Opening hours", "What are the opening hours?"),
    ("entry_fee", "Entry fee", "What is the entry fee?"),
    ("best_time", "Best time to visit", "When is the best time to visit?"),
    ("how_to_reach", "How to reach", "How can visitors reach this place?"),
    ("road_distance", "Road distance and starting point", "What is the road distance?"),
)

def value(data, key):
    item = data.get(key)
    return item.strip() if isinstance(item, str) else ""

def checked_date(raw):
    if not isinstance(raw, str) or len(raw) != 10:
        return ""
    try:
        parsed = date.fromisoformat(raw)
        return raw if parsed.isoformat() == raw and parsed <= date.today() else ""
    except ValueError:
        return ""

def publication_date(timestamp):
    if not isinstance(timestamp, int) or isinstance(timestamp, bool) or timestamp <= 0:
        return ""
    try:
        return datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat()
    except (ValueError, OverflowError, OSError):
        return ""

def https_url(raw):
    if not isinstance(raw, str) or not raw or any(c.isspace() for c in raw):
        return ""
    try:
        url = urlsplit(raw)
        return raw if url.scheme == "https" and url.hostname and not url.username and not url.password else ""
    except ValueError:
        return ""

def absolute_image(origin, raw):
    if isinstance(raw, str) and raw.startswith("/api/v1/media/"):
        return origin + raw
    return https_url(raw)

def source_url(data):
    return https_url(value(data, "source"))

def location(data):
    return ", ".join(dict.fromkeys(filter(None, (
        value(data, "location"), value(data, "city"), value(data, "district"),
        "Madhya Pradesh, India"))))

def questions(data, children):
    title = value(data, "title")
    result = [("Where is " + title + " located?", location(data))]
    if value(data, "description"):
        result.append(("What is " + title + " known for?", value(data, "description")))
    for key, _, question in TRAVEL_FIELDS:
        if value(data, key):
            result.append((question, value(data, key)))
    if value(data, "visit_tip"):
        result.append(("What should visitors know before visiting?", value(data, "visit_tip")))
    for child in children:
        k = child.get("data", {})
        q, answer = value(k, "title"), value(k, "description")
        if child.get("kind") == "knowledge" and q.endswith("?") and answer and source_url(k):
            if q.casefold() not in {question.casefold() for question, _ in result}:
                result.append((q, answer))
    return result[:15]

def destination_schema(origin, path, data, children):
    url = origin + path
    node = {"@context": "https://schema.org", "@type": "TouristDestination",
            "@id": url + "#destination", "name": value(data, "title"),
            "url": url, "description": value(data, "description"),
            "address": {"@type": "PostalAddress", "addressRegion": "Madhya Pradesh",
                        "addressCountry": "IN"}}
    locality = value(data, "city") or value(data, "district")
    if locality:
        node["address"]["addressLocality"] = locality
    if value(data, "location"):
        node["address"]["streetAddress"] = value(data, "location")
    if value(data, "hindi"):
        node["alternateName"] = value(data, "hindi")
    cover = absolute_image(origin, data.get("image"))
    if cover:
        node["image"] = [cover]
    lat, lon = data.get("latitude"), data.get("longitude")
    scope = value(data, "coordinate_scope").lower()
    if (all(isinstance(x, (int, float)) and not isinstance(x, bool) and isfinite(x) for x in (lat, lon))
            and -90 <= lat <= 90 and -180 <= lon <= 180 and (lat, lon) != (0, 0)
            and not any(word in scope for word in ("approx", "district", "city centre", "city center", "village centre", "village center"))):
        node["geo"] = {"@type": "GeoCoordinates", "latitude": lat, "longitude": lon}
    attractions = [{"@type": "TouristAttraction", "name": value(c.get("data", {}), "title")}
                   for c in children if c.get("kind") == "attractions" and value(c.get("data", {}), "title")]
    if attractions:
        node["includesAttraction"] = attractions
    return node

def page_graph(origin, path, title, description, settings, primary=None, details=None):
    url = origin + path
    brand = value(settings, "name") or "MPGhoomo"
    publisher = {"@type": "Organization", "@id": origin + "/#organization",
                 "name": brand, "url": origin + "/",
                 "logo": {"@type": "ImageObject", "url": absolute_image(origin, settings.get("logo")) or origin + "/assets/mark.svg"}}
    operator = value(settings, "operator_name")
    if operator and operator != brand:
        publisher["parentOrganization"] = {"@type": "Organization", "name": operator}
    graph = [publisher, {"@type": "WebSite", "@id": origin + "/#website",
                        "name": brand, "url": origin + "/", "inLanguage": ["en", "hi"],
                        "publisher": {"@id": publisher["@id"]}}]
    page = {"@type": "WebPage", "@id": url + "#webpage", "url": url,
            "name": title, "description": description,
            "isPartOf": {"@id": origin + "/#website"},
            "publisher": {"@id": publisher["@id"]}}
    if primary and primary.get("@id"):
        page["mainEntity"] = {"@id": primary["@id"]}
    if details:
        data, children, modified = details
        page["inLanguage"] = ["en", "hi"] if value(data, "description_hi") else ["en"]
        author = value(data, "editor_name")
        if author:
            page["author"] = {"@type": "Person", "name": author}
        if modified:
            page["dateModified"] = modified
        source = source_url(data)
        if source:
            page["citation"] = [source]
        crumb_id = url + "#breadcrumb"
        page["breadcrumb"] = {"@id": crumb_id}
        graph.append({"@type": "BreadcrumbList", "@id": crumb_id, "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": origin + "/"},
            {"@type": "ListItem", "position": 2, "name": "Destinations", "item": origin + "/destinations/"},
            {"@type": "ListItem", "position": 3, "name": value(data, "title"), "item": url}]})
    graph.append(page)
    return {"@context": "https://schema.org", "@graph": graph}

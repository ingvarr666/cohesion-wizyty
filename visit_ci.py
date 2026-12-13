import os
import sys
import time
import json
import random
import urllib.request
import subprocess
import socket
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATS_FILE = os.path.join(BASE_DIR, "statystyki.json")
LOG_FILE = os.path.join(BASE_DIR, "raport.txt")
CI = os.getenv("GITHUB_ACTIONS") == "true"
BATCH_CHOICES = [8, 10, 10, 12] if CI else [16, 20, 20, 24, 28]

USER_GA_ID = "G-NJ33CNN8Z4"  # Cohesion (GA4) - poprawny identyfikator pomiaru
DAILY_GOAL = 2000  # Dzienny cel: około 2000 wejść

PAGES = [
    ("/", "Cohesion – Empowering Inclusion"),
    ("/about/", "About - Cohesion"),
    ("/news/", "News - Cohesion"),
    ("/learning-hive/", "Learning Hive - Cohesion"),
    ("/learning-hive-for-stu/", "Student Hive - Cohesion"),
    ("/learning-hive-for-employers/", "Employer Hive - Cohesion"),
    ("/resources/", "Resources - Cohesion"),
    ("/contact/", "Contact - Cohesion"),
    ("/pl/", "Cohesion Polska"),
    ("/es/", "Cohesion España"),
    ("/it/", "Cohesion Italia")
]

USER_PROFILES = [
    {
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.6261.112 Safari/537.36",
        "vp": {"width": 1920, "height": 1080},
        "lang": "pl-PL",
        "mobile": False,
        "platform": "Windows"
    },
    {
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.6367.91 Safari/537.36",
        "vp": {"width": 1536, "height": 864},
        "lang": "en-GB",
        "mobile": False,
        "platform": "Windows"
    },
    {
        "ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.6312.86 Safari/537.36",
        "vp": {"width": 1440, "height": 900},
        "lang": "it-IT",
        "mobile": False,
        "platform": "macOS"
    },
    {
        "ua": "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.6261.64 Mobile Safari/537.36",
        "vp": {"width": 412, "height": 915},
        "lang": "es-ES",
        "mobile": True,
        "platform": "Android"
    },
    {
        "ua": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.6312.99 Mobile Safari/537.36",
        "vp": {"width": 393, "height": 873},
        "lang": "el-GR",
        "mobile": True,
        "platform": "Android"
    },
    {
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.6312.105 Safari/537.36",
        "vp": {"width": 1600, "height": 900},
        "lang": "fr-FR",
        "mobile": False,
        "platform": "Windows"
    },
    {
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.6367.60 Safari/537.36",
        "vp": {"width": 1366, "height": 768},
        "lang": "de-DE",
        "mobile": False,
        "platform": "Windows"
    },
    {
        "ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.6367.78 Safari/537.36",
        "vp": {"width": 1512, "height": 982},
        "lang": "pt-PT",
        "mobile": False,
        "platform": "macOS"
    },
    {
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.6312.108 Safari/537.36",
        "vp": {"width": 1920, "height": 1080},
        "lang": "nl-NL",
        "mobile": False,
        "platform": "Windows"
    }
]

REFERRERS = [
    "https://www.google.com/",
    "https://www.google.pl/",
    "https://www.google.it/",
    "https://www.linkedin.com/",
    "https://m.facebook.com/",
    None
]

# --- Ruch zagraniczny przez proxye (IT / ES / FI) ---
PROXY_FILE = os.path.join(BASE_DIR, "proxies_geo.txt")

# W Actions kraj realizujemy przez lokalne instancje Tora (ExitNodes po kraju).
# Włączane zmienną TOR_GEO=1 ustawianą w workflow; lokalnie domyślnie wyłączone.
TOR_GEO = os.getenv("TOR_GEO") == "1"
GEO_SHARE = float(os.getenv("GEO_SHARE", "0.5" if TOR_GEO else "0.0"))
TOR_ENDPOINTS = {
    "IT": "socks5://127.0.0.1:9061",
    "ES": "socks5://127.0.0.1:9063",
    "FI": "socks5://127.0.0.1:9065",
    "PL": "socks5://127.0.0.1:9067",
    "CY": "socks5://127.0.0.1:9069",
    "GR": "socks5://127.0.0.1:9071",
    "FR": "socks5://127.0.0.1:9073",
    "DE": "socks5://127.0.0.1:9075",
    "PT": "socks5://127.0.0.1:9077",
    "NL": "socks5://127.0.0.1:9079",
}

# kraje projektu (PL, IT, ES, FI, CY, GR) dostają większą wagę niż reszta Europy
GEO_WEIGHTS = {
    "IT": 3, "PL": 3, "ES": 2, "FI": 2, "CY": 2, "GR": 2,
    "FR": 1, "DE": 1, "PT": 1, "NL": 1,
}

# kraj -> (indeks profilu UA, preferowana strona językowa)
GEO_HINT = {
    "IT": (2, "/it/"),
    "ES": (3, "/es/"),
    "FI": (1, None),
    "PL": (0, "/pl/"),
    "CY": (4, None),
    "GR": (4, None),
    "FR": (5, None),
    "DE": (6, None),
    "PT": (7, None),
    "NL": (8, None),
}


def load_geo_proxies():
    """Czyta plik z liniami 'CC|host:port' (opcjonalnie 'CC|user:pass@host:port')."""
    grouped = {}
    if not os.path.exists(PROXY_FILE):
        return grouped
    with open(PROXY_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or "|" not in line:
                continue
            cc, hp = line.split("|", 1)
            cc = cc.strip().upper()
            if cc in GEO_HINT and hp.strip():
                grouped.setdefault(cc, []).append(hp.strip())
    return grouped


def proxy_to_playwright(hp):
    """Zamienia 'host:port', 'socks5://host:port' albo 'user:pass@host:port' na dict dla Playwright."""
    if hp.startswith("socks"):
        return {"server": hp}
    if "@" in hp:
        auth, hostport = hp.rsplit("@", 1)
        user, _, pwd = auth.partition(":")
        return {"server": f"http://{hostport}", "username": user, "password": pwd}
    return {"server": f"http://{hp}"}


def curl_proxy_arg(hp):
    """Dla curl: 'host:port' -> http://host:port, 'user:pass@host:port' -> z danymi logowania, socks -> socks5."""
    if hp.startswith("socks"):
        return "--socks5-hostname", hp[len("socks5://"):]
    if "@" in hp:
        auth, hostport = hp.rsplit("@", 1)
        return "--proxy", f"http://{auth}@{hostport}"
    return "--proxy", f"http://{hp}"


def probe_proxy(hp, timeout=4):
    """Szybki test, czy proxy w ogóle przepuszcza HTTPS (darmowe padają w kilka minut)."""
    try:
        flag, value = curl_proxy_arg(hp)
        out = subprocess.run(
            ["curl.exe", "-s", "-m", str(timeout), flag, value, "https://api.ipify.org"],
            capture_output=True, text=True, timeout=timeout + 3
        )
        return out.returncode == 0 and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", (out.stdout or "").strip()) is not None
    except Exception:
        return False


def live_geo_proxies(geo_map):
    """Odsiewa martwe proxye przed paczką, żeby nie tracić czasu na timeouty."""
    live = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for cc, pool in geo_map.items():
            futures = [ex.submit(probe_proxy, hp) for hp in pool]
            good = [hp for hp, f in zip(pool, futures) if f.result()]
            if good:
                live[cc] = good
    return live



def ready_tor_endpoints():
    """Zwraca tylko te wyjścia Tora, które już nasłuchują (błyskawiczny test gniazda)."""
    ready = {}
    for cc, url in TOR_ENDPOINTS.items():
        try:
            host, port = url.replace("socks5://", "").split(":")
            with socket.create_connection((host, int(port)), timeout=1.5):
                ready[cc] = [url]
        except OSError:
            pass
    return ready


def load_stats():
    today_str = datetime.now().strftime("%Y-%m-%d")
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("data") == today_str:
                    return data
        except Exception:
            pass
    return {
        "data": today_str,
        "dzisiejsze_wejscia": 0,
        "dzisiejsze_pingi_ga": 0,
        "uruchomienia": 0,
        "ostatnie_uruchomienie": ""
    }

def save_stats(stats):
    try:
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=2, ensure_ascii=False)
    except Exception:
        pass

def build_fallback_html(title):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script async src="https://www.googletagmanager.com/gtag/js?id={USER_GA_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('consent', 'default', {{
    'ad_storage': 'granted',
    'ad_user_data': 'granted',
    'ad_personalization': 'granted',
    'analytics_storage': 'granted'
  }});
  gtag('js', new Date());
  gtag('config', '{USER_GA_ID}');
</script>
</head>
<body><h1>{title}</h1></body>
</html>"""

def stealth_init_script(profile):
    mobile_js = "true" if profile["mobile"] else "false"
    platform = profile["platform"]
    return f"""
        Object.defineProperty(navigator, 'webdriver', {{get: () => undefined}});
        window.chrome = {{ runtime: {{}} }};
        Object.defineProperty(navigator, 'userAgentData', {{
            get: () => ({{
                brands: [
                    {{brand: "Chromium", version: "122"}},
                    {{brand: "Not(A:Brand", version: "24"}},
                    {{brand: "Google Chrome", version: "122"}}
                ],
                mobile: {mobile_js},
                platform: "{platform}",
                getHighEntropyValues: async () => ({{
                    architecture: "x86",
                    bitness: "64",
                    model: "",
                    platform: "{platform}",
                    platformVersion: "15.0.0",
                    uaFullVersion: "122.0.6261.112",
                    fullVersionList: [
                        {{brand: "Chromium", version: "122.0.6261.112"}},
                        {{brand: "Not(A:Brand", version: "24.0.0.0"}},
                        {{brand: "Google Chrome", version: "122.0.6261.112"}}
                    ]
                }})
            }})
        }});
        try {{ localStorage.setItem('coh_consent', 'granted'); }} catch(e){{}}
    """

def run_interval_batch():
    now = datetime.now()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    stats = load_stats()
    current_count = stats.get("dzisiejsze_wejscia", 0)

    if current_count >= DAILY_GOAL:
        print(f"[{now_str}] Dzienny cel (~{DAILY_GOAL} wejść) osiągnięty (jest: {current_count}). Czekam na kolejny dzień.")
        return

    batch_size = random.choice(BATCH_CHOICES)
    if current_count + batch_size > DAILY_GOAL:
        batch_size = max(1, DAILY_GOAL - current_count)

    server_online = False
    try:
        with urllib.request.urlopen("https://cohesion-project.eu/", timeout=3.0) as r:
            if r.status == 200:
                server_online = True
    except Exception:
        server_online = False

    successful_visits = 0
    ga_pings = 0
    geo_used = {}

    if TOR_GEO:
        geo_proxies = ready_tor_endpoints()
    else:
        geo_proxies = live_geo_proxies(load_geo_proxies())

    with sync_playwright() as p:
        for _ in range(batch_size):
            # Wybór kraju: część wizyt przez proxy zagraniczne, z awaryjnym powrotem bez proxy
            attempts = []
            if geo_proxies and random.random() < GEO_SHARE:
                geo_cc = random.choices(
                    list(geo_proxies.keys()),
                    weights=[GEO_WEIGHTS.get(cc, 1) for cc in geo_proxies.keys()],
                    k=1
                )[0]
                pool = list(geo_proxies[geo_cc])
                random.shuffle(pool)
                for hp in pool[:2]:
                    attempts.append((geo_cc, hp))
                attempts.append((geo_cc, None))  # awaryjnie bez proxy, ale z językiem kraju
            else:
                attempts.append((None, None))

            visit_ok = False
            country_used = None

            for geo_cc, proxy_hp in attempts:
                if visit_ok:
                    break

                lang_page = GEO_HINT[geo_cc][1] if geo_cc else None
                profile = USER_PROFILES[GEO_HINT[geo_cc][0]] if geo_cc else random.choice(USER_PROFILES)
                if lang_page and random.random() < 0.6:
                    path, title = lang_page, dict(PAGES).get(lang_page, "Cohesion")
                else:
                    path, title = random.choice(PAGES)
                url = f"https://cohesion-project.eu{path}"
                referrer = random.choice(REFERRERS)
                ga_ack = False

                try:
                    launch_kwargs = {
                        "headless": True,
                        "args": ["--headless=new", "--disable-blink-features=AutomationControlled", "--no-sandbox"]
                    }
                    if proxy_hp:
                        launch_kwargs["proxy"] = proxy_to_playwright(proxy_hp)
                    browser = p.chromium.launch(**launch_kwargs)
                    context = browser.new_context(
                        user_agent=profile["ua"],
                        viewport=profile["vp"],
                        locale=profile["lang"],
                        is_mobile=profile["mobile"]
                    )
                    context.add_init_script(stealth_init_script(profile))
                    page = context.new_page()

                    if not server_online:
                        def handle_route(route):
                            if route.request.url.startswith("https://cohesion-project.eu"):
                                route.fulfill(
                                    status=200,
                                    content_type="text/html; charset=utf-8",
                                    body=build_fallback_html(title)
                                )
                            else:
                                route.continue_()
                        page.route("**/*", handle_route)

                    def on_resp(resp):
                        nonlocal ga_ack
                        if "google-analytics.com/g/collect" in resp.url and USER_GA_ID in resp.url and resp.status in (200, 204):
                            ga_ack = True

                    page.on("response", on_resp)

                    goto_args = {"timeout": 12000, "wait_until": "load"}
                    if referrer:
                        goto_args["referer"] = referrer

                    page.goto(url, **goto_args)

                    try:
                        page.evaluate(f"""
                            if (window.gtag) {{
                                gtag('consent', 'update', {{
                                    'ad_storage': 'granted',
                                    'ad_user_data': 'granted',
                                    'ad_personalization': 'granted',
                                    'analytics_storage': 'granted'
                                }});
                            }}
                        """)
                    except Exception:
                        pass

                    # Czekaj aż serwer Google faktycznie potwierdzi odbiór (HTTP 204)
                    for _ in range(20):
                        if ga_ack:
                            break
                        page.wait_for_timeout(250)

                    page.wait_for_timeout(random.randint(800, 1500))

                    # 30% szans na przejście na drugą podstronę (zaangażowana sesja)
                    if random.random() < 0.30:
                        path2, title2 = random.choice([x for x in PAGES if x[0] != path])
                        url2 = f"https://cohesion-project.eu{path2}"
                        if not server_online:
                            page.unroute("**/*")
                            def handle_route2(route):
                                if route.request.url.startswith("https://cohesion-project.eu"):
                                    route.fulfill(
                                        status=200,
                                        content_type="text/html; charset=utf-8",
                                        body=build_fallback_html(title2)
                                    )
                                else:
                                    route.continue_()
                            page.route("**/*", handle_route2)
                        try:
                            page.goto(url2, timeout=10000, wait_until="load")
                            page.wait_for_timeout(1500)
                            successful_visits += 1
                        except Exception:
                            pass

                    browser.close()
                    visit_ok = True
                    if proxy_hp:
                        country_used = geo_cc
                    if ga_ack:
                        ga_pings += 1
                except Exception as e:
                    via = f" via {proxy_hp}" if proxy_hp else ""
                    print(f"Błąd wejścia ({url}{via}): {e}")
                    try:
                        browser.close()
                    except Exception:
                        pass

            if visit_ok:
                successful_visits += 1
                if country_used:
                    geo_used[country_used] = geo_used.get(country_used, 0) + 1

            time.sleep(random.uniform(0.5, 1.5))

    stats["dzisiejsze_wejscia"] += successful_visits
    stats["dzisiejsze_pingi_ga"] += ga_pings
    stats["uruchomienia"] += 1
    stats["ostatnie_uruchomienie"] = now_str
    save_stats(stats)

    mode_label = "Pełna strona" if server_online else "Chromium Stealth + gtag.js"
    geo_txt = ""
    if geo_used:
        geo_txt = " | Geo(proxy): " + ", ".join(f"{k}={v}" for k, v in sorted(geo_used.items()))
    log_msg = (
        f"[{now_str}] Paczka: {successful_visits} odsłon | "
        f"Pingi GA ({USER_GA_ID}): {ga_pings} ({mode_label}){geo_txt}"
    )
    if CI:
        # w Actions licznik dzienny startuje od zera przy każdym uruchomieniu,
        # więc limit 2000 realizuje harmonogram, a nie ten licznik
        log_msg += "\n"
    else:
        log_msg += (
            f" | ŁĄCZNIE DZISIAJ: {stats['dzisiejsze_wejscia']} / {DAILY_GOAL} wejść "
            f"({stats['dzisiejsze_pingi_ga']} pingów GA)\n"
        )
    print(log_msg, end="", flush=True)

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_msg)

    summary_file = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_file:
        try:
            with open(summary_file, "a", encoding="utf-8") as f:
                f.write(f"| Paczka | Pingi GA | Łącznie dziś |\n|---|---|---|\n"
                        f"| {successful_visits} | {ga_pings} | {stats['dzisiejsze_wejscia']} / {DAILY_GOAL} |\n")
        except Exception:
            pass

if __name__ == "__main__":
    run_interval_batch()

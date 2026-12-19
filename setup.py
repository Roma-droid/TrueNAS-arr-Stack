#!/usr/bin/env python3
"""Prepare a TrueNAS SCALE Compose file and configure supported app links via APIs."""
from __future__ import annotations
import argparse, getpass, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

APP_NAMES = ["seerr", "prowlarr", "profilarr", "bazarr", "sonarr", "radarr", "qbittorrent", "qui", "sabnzbd", "unpackerr", "wizarr", "plex", "jellyfin"]

SERVICE_YAML = {
"seerr": '''  seerr:\n    image: ghcr.io/seerr-team/seerr:latest\n    container_name: seerr\n    init: true\n    environment:\n      TZ: "{tz}"\n    volumes:\n      - "{app}/seerr:/app/config"\n    ports:\n      - "5055:5055"\n    restart: unless-stopped\n''',
"prowlarr": '''  prowlarr:\n    image: lscr.io/linuxserver/prowlarr:latest\n    container_name: prowlarr\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n    volumes:\n      - "{app}/prowlarr:/config"\n    ports:\n      - "9696:9696"\n    restart: unless-stopped\n''',
"profilarr": '''  profilarr:\n    image: ghcr.io/dictionarry-hub/profilarr:latest\n    container_name: profilarr\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n    volumes:\n      - "{app}/profilarr:/config"\n    ports:\n      - "6868:6868"\n    restart: unless-stopped\n''',
"bazarr": '''  bazarr:\n    image: lscr.io/linuxserver/bazarr:latest\n    container_name: bazarr\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n    volumes:\n      - "{app}/bazarr:/config"\n      - "{media}:/media"\n    ports:\n      - "6767:6767"\n    restart: unless-stopped\n''',
"sonarr": '''  sonarr:\n    image: lscr.io/linuxserver/sonarr:latest\n    container_name: sonarr\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n    volumes:\n      - "{app}/sonarr:/config"\n      - "{media}:/media"\n    ports:\n      - "8989:8989"\n    restart: unless-stopped\n''',
"radarr": '''  radarr:\n    image: lscr.io/linuxserver/radarr:latest\n    container_name: radarr\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n    volumes:\n      - "{app}/radarr:/config"\n      - "{media}:/media"\n    ports:\n      - "7878:7878"\n    restart: unless-stopped\n''',
"qbittorrent": '''  qbittorrent:\n    image: lscr.io/linuxserver/qbittorrent:latest\n    container_name: qbittorrent\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n      WEBUI_PORT: "8080"\n      TORRENTING_PORT: "6881"\n    volumes:\n      - "{app}/qbittorrent:/config"\n      - "{media}:/media"\n    ports:\n      - "8080:8080"\n      - "6881:6881"\n      - "6881:6881/udp"\n    restart: unless-stopped\n''',
"qui": '''  qui:\n    image: ghcr.io/autobrr/qui:latest\n    container_name: qui\n    environment:\n      TZ: "{tz}"\n    volumes:\n      - "{app}/qui:/config"\n      - "{media}:/media"\n    ports:\n      - "7476:7476"\n    restart: unless-stopped\n''',
"sabnzbd": '''  sabnzbd:\n    image: lscr.io/linuxserver/sabnzbd:latest\n    container_name: sabnzbd\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n    volumes:\n      - "{app}/sabnzbd:/config"\n      - "{media}:/media"\n    ports:\n      - "8085:8080"\n    restart: unless-stopped\n''',
"unpackerr": '''  unpackerr:\n    image: golift/unpackerr:latest\n    container_name: unpackerr\n    user: "{uid}:{gid}"\n    environment:\n      TZ: "{tz}"\n    volumes:\n      - "{app}/unpackerr:/config"\n      - "{media}:/media"\n    restart: unless-stopped\n''',
"wizarr": '''  wizarr:\n    image: ghcr.io/wizarrrr/wizarr:latest\n    container_name: wizarr\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n      DISABLE_BUILTIN_AUTH: "false"\n    volumes:\n      - "{app}/wizarr:/data"\n    ports:\n      - "5690:5690"\n    restart: unless-stopped\n''',
"plex": '''  plex:\n    image: lscr.io/linuxserver/plex:latest\n    container_name: plex\n    environment:\n      PUID: "{uid}"\n      PGID: "{gid}"\n      TZ: "{tz}"\n      VERSION: "docker"\n    volumes:\n      - "{app}/plex:/config"\n      - "{media}/tv:/tv:ro"\n      - "{media}/movies:/movies:ro"\n    ports:\n      - "32400:32400"\n    restart: unless-stopped\n''',
"jellyfin": '''  jellyfin:\n    image: jellyfin/jellyfin:latest\n    container_name: jellyfin\n    environment:\n      TZ: "{tz}"\n    volumes:\n      - "{app}/jellyfin:/config"\n      - "{app}/jellyfin-cache:/cache"\n      - "{media}:/media:ro"\n    ports:\n      - "8096:8096"\n    restart: unless-stopped\n'''
}

def ask(prompt: str, default: str = "") -> str:
    v = input(f"{prompt}" + (f" [{default}]" if default else "") + ": ").strip()
    return v or default

def secret(prompt: str) -> str:
    return getpass.getpass(prompt + ": ").strip()

def http_json(base: str, path: str, method="GET", key=None, payload=None, headers=None, timeout=20):
    url = base.rstrip("/") + path
    h = {"Accept": "application/json"}
    if key:
        h["X-Api-Key"] = key
    if headers:
        h.update(headers)
    body = None
    if payload is not None:
        h.setdefault("Content-Type", "application/json")
        body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            if not raw:
                return None
            try:
                return json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                return raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {url}: HTTP {e.code}: {detail[:500]}")
    except Exception as e:
        raise RuntimeError(f"Не удалось подключиться к {url}: {e}")

def http_form(base: str, path: str, form: dict[str, str], api_key: str | None = None):
    body = urllib.parse.urlencode(form, doseq=True).encode("utf-8")
    headers = {"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"}
    if api_key:
        headers["X-API-KEY"] = api_key
    req = urllib.request.Request(base.rstrip("/") + path, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return raw.decode("utf-8", errors="replace") if raw else None
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"POST {base.rstrip('/') + path}: HTTP {e.code}: {detail[:500]}")

def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())

def field_list(schema):
    f = schema.get("fields")
    if f is None:
        f = schema.get("config", [])
    return f if isinstance(f, list) else []

def find_schema(items, candidates):
    wanted = {norm(x) for x in candidates}
    for item in items:
        if norm(item.get("implementation", "")) in wanted:
            return item
    names = ", ".join(str(x.get("implementation")) for x in items)
    raise RuntimeError(f"API schema not found for {candidates}. Available: {names}")

def set_schema_fields(schema, values):
    values = {norm(k): v for k, v in values.items()}
    fields = field_list(schema)
    for f in fields:
        n = norm(f.get("name", ""))
        if n in values:
            f["value"] = values[n]
    return fields

def upsert_arr_download_client(base, key, schema_path, version, implementation_names, label, values, protocol):
    schema = find_schema(http_json(base, schema_path, key=key), implementation_names)
    payload = {
        "enable": True, "name": label, "protocol": protocol, "priority": 1,
        "implementation": schema.get("implementation"),
        "configContract": schema.get("configContract"),
        "fields": set_schema_fields(schema, values), "tags": []
    }
    path = f"/api/v{version}/downloadclient"
    current = http_json(base, path, key=key) or []
    existing = next((x for x in current if x.get("name") == label), None)
    if existing:
        payload["id"] = existing["id"]
        http_json(base, path + "/" + str(existing["id"]), "PUT", key, payload)
        print(f"  Обновлён {label} в {base}")
    else:
        http_json(base, path, "POST", key, payload)
        print(f"  Добавлен {label} в {base}")
    try:
        http_json(base, f"/api/v{version}/downloadclient/test", "POST", key, payload)
        print(f"  Тест {label}: OK")
    except Exception as e:
        print(f"  Тест клиента не прошёл/endpoint отличается: {e}")

def upsert_prowlarr_app(prowlarr, pkey, impl, name, target_host, target_port, arr_key):
    schemas = http_json(prowlarr, "/api/v1/applications/schema", key=pkey)
    schema = find_schema(schemas, [impl])
    values = {
        "name": name, "host": target_host, "port": target_port,
        "apiKey": arr_key, "api key": arr_key, "syncLevel": "full",
        "useSsl": False, "baseUrl": ""
    }
    payload = {
        "name": name, "syncLevel": "full",
        "implementation": schema.get("implementation"),
        "configContract": schema.get("configContract"),
        "fields": set_schema_fields(schema, values),
        "implementationName": schema.get("implementationName", impl),
        "infoLink": schema.get("infoLink", ""), "tags": []
    }
    path = "/api/v1/applications"
    current = http_json(prowlarr, path, key=pkey) or []
    existing = next((x for x in current if x.get("name") == name), None)
    if existing:
        payload["id"] = existing["id"]
        http_json(prowlarr, path + "/" + str(existing["id"]), "PUT", pkey, payload)
        print(f"  Prowlarr: обновлено приложение {name}")
    else:
        http_json(prowlarr, path, "POST", pkey, payload)
        print(f"  Prowlarr: добавлено приложение {name}")

def ensure_root_folder(base, key, path):
    endpoint = "/api/v3/rootfolder"
    roots = http_json(base, endpoint, key=key) or []
    if any(x.get("path", "").rstrip("/") == path.rstrip("/") for x in roots):
        print(f"  Root folder существует: {path}")
    else:
        http_json(base, endpoint, "POST", key, {"path": path})
        print(f"  Создана root folder: {path}")

def qbit_request(opener, base, path, method="GET", data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(base.rstrip("/") + path, data=body, headers=headers, method=method)
    with opener.open(req, timeout=20) as r:
        return r.read().decode("utf-8", errors="replace")

def configure_qbit(base, username, password, tv_save_path, movie_save_path):
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    result = qbit_request(opener, base, "/api/v2/auth/login", "POST", {"username": username, "password": password})
    if result.strip() != "Ok.":
        raise RuntimeError("qBittorrent не принял логин/пароль.")
    cats = json.loads(qbit_request(opener, base, "/api/v2/torrents/categories") or "{}")
    for category, savepath in (("tv", tv_save_path), ("movies", movie_save_path)):
        if category not in cats:
            qbit_request(opener, base, "/api/v2/torrents/createCategory", "POST", {"category": category, "savePath": savepath})
            print(f"  qBittorrent: категория {category} создана")
        else:
            # Do not overwrite user's existing category save path.
            print(f"  qBittorrent: категория {category} уже есть; оставлена без изменений")

def discover_profile(base, key, endpoint):
    profiles = http_json(base, endpoint, key=key)
    if not profiles:
        raise RuntimeError(f"No profiles returned by {base}{endpoint}")
    # Use the first existing profile; user can change it in the app UI later.
    p = profiles[0]
    return int(p["id"]), str(p.get("name", "Default"))

def setup_seerr(seerr, seerr_key, sonarr_api_url, radarr_api_url, sonarr_key, radarr_key,
                sonarr_host, radarr_host, sonarr_root, radarr_root):
    # Seerr's current API expects an existing profile and root directory for each Arr instance.
    s_prof_id, s_prof_name = discover_profile(sonarr_api_url, sonarr_key, "/api/v3/qualityprofile")
    r_prof_id, r_prof_name = discover_profile(radarr_api_url, radarr_key, "/api/v3/qualityprofile")
    settings = [
        ("sonarr", {"name":"Sonarr","hostname":sonarr_host,"port":8989,"apiKey":sonarr_key,
         "useSsl":False,"baseUrl":"","activeProfileId":s_prof_id,"activeProfileName":s_prof_name,
         "activeDirectory":sonarr_root,"activeLanguageProfileId":1,"is4k":False,
         "enableSeasonFolders":True,"isDefault":True,"externalUrl":"","syncEnabled":False,"preventSearch":False}),
        ("radarr", {"name":"Radarr","hostname":radarr_host,"port":7878,"apiKey":radarr_key,
         "useSsl":False,"baseUrl":"","activeProfileId":r_prof_id,"activeProfileName":r_prof_name,
         "activeDirectory":radarr_root,"is4k":False,"minimumAvailability":"released",
         "isDefault":True,"externalUrl":"","syncEnabled":False,"preventSearch":False})
    ]
    for app, payload in settings:
        path = f"/api/v1/settings/{app}"
        existing = http_json(seerr, path, key=seerr_key) or []
        match = next((x for x in existing if x.get("name") == payload["name"]), None)
        if match:
            payload["id"] = match.get("id")
            http_json(seerr, path + "/" + str(match["id"]), "PUT", seerr_key, payload)
            print(f"  Seerr: обновлено подключение {app}")
        else:
            http_json(seerr, path, "POST", seerr_key, payload)
            print(f"  Seerr: добавлено подключение {app}")

def setup_bazarr(bazarr, bazarr_key, sonarr_key, radarr_key, sonarr_host, radarr_host):
    # Bazarr requires form-encoded fields with names matching the settings UI.
    http_json(bazarr, "/api/system/settings", key=bazarr_key)
    form = {
        "settings-general-use_sonarr": "true",
        "settings-general-use_radarr": "true",
        "settings-sonarr-ip": sonarr_host,
        "settings-sonarr-port": "8989",
        "settings-sonarr-base_url": "",
        "settings-sonarr-ssl": "false",
        "settings-sonarr-apikey": sonarr_key,
        "settings-radarr-ip": radarr_host,
        "settings-radarr-port": "7878",
        "settings-radarr-base_url": "",
        "settings-radarr-ssl": "false",
        "settings-radarr-apikey": radarr_key
    }
    http_form(bazarr, "/api/system/settings", form, bazarr_key)
    print("  Bazarr: подключены Sonarr и Radarr. Языковой профиль Russian нужно включить в UI.")

def write_unpackerr(config_dir, sonarr_key, radarr_key, sonarr_host, radarr_host):
    d = Path(config_dir) / "unpackerr"
    d.mkdir(parents=True, exist_ok=True)
    path = d / "unpackerr.conf"
    content = (
        "# Created by TrueNAS Media Stack setup.py; keep this file private.\n"
        f"[sonarr.main]\nurl = 'http://{sonarr_host}:8989'\n"
        f"api_key = {json.dumps(sonarr_key)}\n\n"
        f"[radarr.main]\nurl = 'http://{radarr_host}:7878'\n"
        f"api_key = {json.dumps(radarr_key)}\n"
    )
    path.write_text(content, encoding="utf-8")
    try: os.chmod(path, 0o600)
    except OSError: pass
    print(f"  Unpackerr config: {path}; перезапустите только Unpackerr в Apps UI")

def prepare(args):
    pool = Path(args.pool).resolve()
    if not str(pool).startswith("/mnt/") or not pool.is_dir():
        raise SystemExit("Путь пула должен существовать, например /mnt/tank")
    app_root = pool / "apps" / "media-stack"
    appdata = app_root / "config"
    media = pool / "media"
    app_root.mkdir(parents=True, exist_ok=True)
    for name in APP_NAMES + ["jellyfin-cache"]:
        (appdata / name).mkdir(parents=True, exist_ok=True)
    for rel in ["downloads/torrents/tv", "downloads/torrents/movies", "downloads/torrents/incomplete", "downloads/usenet/incomplete", "downloads/usenet/complete", "tv", "movies"]:
        (media / rel).mkdir(parents=True, exist_ok=True)

    print("Какие приложения уже установлены и должны быть сохранены (не создавать дубликат)?")
    print(", ".join(APP_NAMES))
    raw = ask("Список через запятую; Enter = сохранить существующие Seerr/Jellyfin; '-' = собрать все 13", "seerr,jellyfin")
    exclude = set() if raw.strip() == "-" else {x.strip().lower() for x in raw.split(",") if x.strip()}
    invalid = exclude - set(APP_NAMES)
    if invalid:
        raise SystemExit("Неизвестные приложения: " + ", ".join(sorted(invalid)))

    env = {"app":str(appdata), "media":str(media), "uid":str(args.uid), "gid":str(args.gid), "tz":args.timezone}
    selected = [x for x in APP_NAMES if x not in exclude]
    compose = "name: media-stack\nservices:\n" + "".join(SERVICE_YAML[x].format(**env) for x in selected)
    (app_root / "compose.yaml").write_text(compose, encoding="utf-8")
    info = {"pool":str(pool),"app_root":str(app_root),"appdata":str(appdata),"media":str(media),"uid":args.uid,"gid":args.gid,"timezone":args.timezone,"excluded":sorted(exclude),"services_in_compose":selected}
    (app_root / "install-info.json").write_text(json.dumps(info,indent=2),encoding="utf-8")
    try: os.chmod(app_root / "install-info.json",0o600)
    except OSError: pass
    print("\nФайлы подготовлены:")
    print(" Compose:", app_root / "compose.yaml")
    print(" Configs:", appdata)
    print(" Media:  ", media)
    print("\nСледующий этап: Apps -> Discover Apps -> Install via YAML; вставьте compose.yaml.")
    print("После запуска приложений и завершения их первичных мастеров запустите: python3 setup.py configure --pool", pool)
    if exclude:
        print("Существующие приложения не будут удалены/изменены на этапе подготовки: " + ", ".join(sorted(exclude)))

def configure(args):
    info_file = Path(args.pool).resolve() / "apps" / "media-stack" / "install-info.json"
    if not info_file.exists():
        raise SystemExit("Сначала выполните команду prepare")
    info = json.loads(info_file.read_text(encoding="utf-8"))
    host = ask("IP TrueNAS", "192.168.122.198")
    prowlarr = ask("Prowlarr URL", f"http://{host}:9696")
    sonarr = ask("Sonarr URL", f"http://{host}:8989")
    radarr = ask("Radarr URL", f"http://{host}:7878")
    qbit = ask("qBittorrent URL", f"http://{host}:8080")
    sab = ask("SABnzbd URL", f"http://{host}:8085")
    pkey = secret("Prowlarr API key")
    skey = secret("Sonarr API key")
    rkey = secret("Radarr API key")
    quser = ask("qBittorrent username", "admin")
    qpass = secret("qBittorrent WebUI password")
    sabkey = secret("SABnzbd API key")

    # Container-to-container names work only when both apps share this Compose network.
    services = set(info.get("services_in_compose", []))
    qbit_default = "qbittorrent" if {"qbittorrent", "sonarr", "radarr"}.issubset(services) else host
    sab_default = "sabnzbd" if {"sabnzbd", "sonarr", "radarr"}.issubset(services) else host
    arr_default = "sonarr" if {"prowlarr", "sonarr"}.issubset(services) else host
    rad_default = "radarr" if {"prowlarr", "radarr"}.issubset(services) else host
    qbit_internal = ask("qBittorrent host as seen by Sonarr/Radarr", qbit_default)
    sab_internal = ask("SABnzbd host as seen by Sonarr/Radarr", sab_default)
    sonarr_internal = ask("Sonarr host as seen by Prowlarr/Bazarr/Unpackerr", arr_default)
    radarr_internal = ask("Radarr host as seen by Prowlarr/Bazarr/Unpackerr", rad_default)

    print("\nПроверка API")
    http_json(prowlarr,"/api/v1/system/status",key=pkey); print("  Prowlarr OK")
    http_json(sonarr,"/api/v3/system/status",key=skey); print("  Sonarr OK")
    http_json(radarr,"/api/v3/system/status",key=rkey); print("  Radarr OK")
    # SABnzbd API check
    sab_path = "/api?mode=version&output=json&apikey=" + urllib.parse.quote(sabkey)
    http_json(sab, sab_path); print("  SABnzbd OK")

    print("\nПути внутри контейнеров (для уже установленных приложений можно указать их прежние пути)")
    sonarr_root = ask("Корневая папка сериалов внутри Sonarr", "/media/tv")
    radarr_root = ask("Корневая папка фильмов внутри Radarr", "/media/movies")
    qbit_tv_path = ask("Путь загрузки категории tv внутри qBittorrent", "/media/downloads/torrents/tv")
    qbit_movies_path = ask("Путь загрузки категории movies внутри qBittorrent", "/media/downloads/torrents/movies")

    print("\nКатегории qBittorrent")
    configure_qbit(qbit,quser,qpass,qbit_tv_path,qbit_movies_path)

    print("\nКорневые папки Sonarr/Radarr")
    ensure_root_folder(sonarr,skey,sonarr_root)
    ensure_root_folder(radarr,rkey,radarr_root)

    print("\nDownload clients")
    for base,key,category in [(sonarr,skey,"tv"),(radarr,rkey,"movies")]:
        upsert_arr_download_client(base,key,"/api/v3/downloadclient/schema",3,["QBittorrent","qBittorrent"],"qBittorrent",{"host":qbit_internal,"port":8080,"username":quser,"password":qpass,"category":category,"useSsl":False},"torrent")
        upsert_arr_download_client(base,key,"/api/v3/downloadclient/schema",3,["Sabnzbd","SABnzbd"],"SABnzbd",{"host":sab_internal,"port":8080,"apiKey":sabkey,"category":category,"useSsl":False},"usenet")

    print("\nProwlarr -> Sonarr/Radarr")
    # Internal Docker DNS is correct for all services in this same compose project.
    upsert_prowlarr_app(prowlarr,pkey,"Sonarr","Sonarr", sonarr_internal,8989,skey)
    upsert_prowlarr_app(prowlarr,pkey,"Radarr","Radarr", radarr_internal,7878,rkey)

    write_unpackerr(info["appdata"],skey,rkey,sonarr_internal,radarr_internal)

    # Bazarr can be configured through its form-encoded settings API.
    bazarr_url = ask("Bazarr URL (Enter to skip)", f"http://{host}:6767")
    if bazarr_url:
        bazarr_key = secret("Bazarr API key (visible in its config.yaml)")
        setup_bazarr(bazarr_url,bazarr_key,skey,rkey,sonarr_internal,radarr_internal)

    # Seerr service integration is optional, as users may be retaining an existing Seerr instance.
    seerr_default = f"http://{host}:30357" if "seerr" in info.get("excluded", []) else f"http://{host}:5055"
    seerr_url = ask("Seerr URL (Enter to skip)", seerr_default)
    if seerr_url:
        seerr_key = secret("Seerr API key")
        seerr_sonarr_default = "sonarr" if {"seerr", "sonarr"}.issubset(services) else host
        seerr_radarr_default = "radarr" if {"seerr", "radarr"}.issubset(services) else host
        seerr_sonarr_host = ask("Sonarr host as seen by Seerr (no http://)", seerr_sonarr_default)
        seerr_radarr_host = ask("Radarr host as seen by Seerr (no http://)", seerr_radarr_default)
        setup_seerr(seerr_url,seerr_key,sonarr,radarr,skey,rkey,seerr_sonarr_host,seerr_radarr_host,sonarr_root,radarr_root)

    print("\nОсновные связи применены. Проверьте тесты в интерфейсах.")
    print("Prowlarr: добавьте свои индексаторы и включите Sync App Indexers.")
    print("SABnzbd: настройте своего провайдера Usenet и TLS в его интерфейсе.")
    print("Bazarr / Profilarr / qui / Wizarr / Plex / Jellyfin требуют первичной авторизации; см. MANUAL.md.")
    print("Этот сценарий не включает VPN-маршрутизацию qBittorrent.")

def main():
    p=argparse.ArgumentParser(description="TrueNAS Media Stack one-file setup + API bootstrap")
    sub=p.add_subparsers(dest="command",required=True)
    pr=sub.add_parser("prepare",help="Create folders and TrueNAS Compose YAML")
    pr.add_argument("--pool",default="/mnt/tank")
    pr.add_argument("--uid",default="568")
    pr.add_argument("--gid",default="568")
    pr.add_argument("--timezone",default="Asia/Jerusalem")
    pr.set_defaults(func=prepare)
    co=sub.add_parser("configure",help="Apply API connections after containers are initialized")
    co.add_argument("--pool",default="/mnt/tank")
    co.set_defaults(func=configure)
    args=p.parse_args()
    if os.geteuid()!=0 and args.command=="prepare":
        print("Совет: запускайте prepare через sudo/root в TrueNAS Shell, чтобы создавать каталоги.")
    args.func(args)

if __name__=="__main__":
    try: main()
    except KeyboardInterrupt: print("\nОстановлено."); sys.exit(130)
    except Exception as e: print("\nОШИБКА:",e); sys.exit(1)

import socket
import urllib.request
import urllib.parse
import http.cookiejar
import re

ROUTER_IP = "192.168.1.1"
ROUTER_USER = "admin"
ROUTER_PASS = "7cfqzxd4q9"
TARGET_PORT = 5000
PROTOCOL = "TCP"

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    finally:
        s.close()

def try_upnp(local_ip, port, proto):
    """Tenta l'apertura immediata tramite UPnP IGD senza login."""
    msg = (
        "M-SEARCH * HTTP/1.1\r\n"
        "HOST: 239.255.255.250:1900\r\n"
        "ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n"
        "MAN: \"ssdp:discover\"\r\n"
        "MX: 2\r\n\r\n"
    ).encode("utf-8")

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3)
    try:
        sock.sendto(msg, ("239.255.255.250", 1900))
        data, _ = sock.recvfrom(4096)
        resp = data.decode("utf-8", errors="ignore")
        loc_match = re.search(r"LOCATION:\s*(http://[^\r\n]+)", resp, re.IGNORECASE)
        if not loc_match:
            return False, "Nessun endpoint UPnP trovato."

        desc_url = loc_match.group(1).strip()
        xml_desc = urllib.request.urlopen(desc_url, timeout=3).read().decode("utf-8", errors="ignore")

        # Cerca il serviceType WANIPConnection o WANPPPConnection
        ctrl_match = re.search(
            r"<serviceType>urn:schemas-upnp-org:service:WAN(?:IP|PPP)Connection:1</serviceType>.*?<controlURL>([^<]+)</controlURL>",
            xml_desc,
            re.DOTALL
        )
        if not ctrl_match:
            return False, "Servizio WANConnection UPnP non esposto."

        base_url = re.match(r"(http://[^/]+)", desc_url).group(1)
        ctrl_path = ctrl_match.group(1).strip()
        if not ctrl_path.startswith("/"):
            ctrl_path = "/" + ctrl_path
        control_url = base_url + ctrl_path

        soap_body = f"""<?xml version="1.0"?>
        <s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
            <s:Body>
                <u:AddPortMapping xmlns:u="urn:schemas-upnp-org:service:WANIPConnection:1">
                    <NewRemoteHost></NewRemoteHost>
                    <NewExternalPort>{port}</NewExternalPort>
                    <NewProtocol>{proto}</NewProtocol>
                    <NewInternalPort>{port}</NewInternalPort>
                    <NewInternalClient>{local_ip}</NewInternalClient>
                    <NewEnabled>1</NewEnabled>
                    <NewPortMappingDescription>WebStream</NewPortMappingDescription>
                    <NewLeaseDuration>0</NewLeaseDuration>
                </u:AddPortMapping>
            </s:Body>
        </s:Envelope>""".encode("utf-8")

        req = urllib.request.Request(
            control_url,
            data=soap_body,
            headers={
                "Content-Type": "text/xml; charset=\"utf-8\"",
                "SOAPAction": "\"urn:schemas-upnp-org:service:WANIPConnection:1#AddPortMapping\""
            }
        )
        urllib.request.urlopen(req, timeout=4)
        return True, f"Porta {port}/{proto} aperta via UPnP verso {local_ip}"
    except Exception as e:
        return False, f"UPnP fallito: {e}"
    finally:
        sock.close()

def http_router_login_and_forward(local_ip, port, proto):
    """Template HTTP POST per router Wind (da adattare ai campi del modello specifico)."""
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    # Endpoint e payload standard (es. Wind Hub / ZTE / D-Link)
    # Verifica con F12 -> Network l'URL esatto del form di login e port forwarding del tuo modello
    login_url = f"http://{ROUTER_IP}/login.cgi"
    login_data = urllib.parse.urlencode({
        "Username": ROUTER_USER,
        "Password": ROUTER_PASS
    }).encode("utf-8")

    try:
        opener.open(login_url, data=login_data, timeout=5)
        pf_url = f"http://{ROUTER_IP}/portforwarding.cgi"
        pf_data = urllib.parse.urlencode({
            "enable": "1",
            "name": "CamServer",
            "protocol": proto,
            "ext_port_start": str(port),
            "ext_port_end": str(port),
            "int_port_start": str(port),
            "int_port_end": str(port),
            "ip_address": local_ip
        }).encode("utf-8")
        res = opener.open(pf_url, data=pf_data, timeout=5)
        return res.status == 200, f"Richiesta HTTP inviata (Status {res.status})"
    except Exception as e:
        return False, f"Errore HTTP router: {e}"

if __name__ == "__main__":
    ip_locale = get_local_ip()
    ok, msg = try_upnp(ip_locale, TARGET_PORT, PROTOCOL)
    if not ok:
        ok, msg = http_router_login_and_forward(ip_locale, TARGET_PORT, PROTOCOL)
    
    # Scrive il log nella cartella locale per verifica via /cmd type port.log
    with open("port.log", "w", encoding="utf-8") as f:
        f.write(f"IP Locale: {ip_locale} | Esito: {ok} | Dettaglio: {msg}\n")
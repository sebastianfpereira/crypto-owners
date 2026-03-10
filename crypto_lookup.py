#!/usr/bin/env python3
"""
Crypto Address Lookup - Consulta información de direcciones Bitcoin y Monero.

IMPORTANTE - Limitaciones técnicas:
- Bitcoin: Las direcciones son pseudo-anónimas. Solo se puede obtener información
  cuando la dirección ha sido etiquetada (exchanges, servicios, listas OFAC).
  La mayoría de direcciones no tienen identidad asociada públicamente.
- Monero: Por diseño de privacidad, NO es posible rastrear el propietario de una
  dirección desde la blockchain. Monero usa firmas de anillo y direcciones ofuscadas.
"""

import argparse
import re
import sys
from pathlib import Path

import requests

# Regex para direcciones Bitcoin (Legacy 1/3, SegWit bc1, Taproot bc1p)
BITCOIN_ADDRESS_PATTERN = re.compile(
    r"^(bc1p|bc1|[13])[a-zA-HJ-NP-Z0-9]{25,90}$"
)

# Monero: estándar (4), subaddresses (8). Longitud típica 95 caracteres.
MONERO_ADDRESS_PATTERN = re.compile(
    r"^4[0-9AB][1-9A-HJ-NP-Za-km-z]{92,94}$|^8[0-9AB][1-9A-HJ-NP-Za-km-z]{92,94}$"
)


def decode_qr_from_image(image_path: str) -> str | None:
    """Decodifica un código QR desde una imagen y retorna el texto."""
    try:
        import cv2
    except ImportError:
        print("Error: opencv-python es necesario para decodificar QR. pip install opencv-python")
        return None

    img = cv2.imread(str(image_path))
    if img is None:
        print(f"Error: No se pudo cargar la imagen: {image_path}")
        return None

    qcd = cv2.QRCodeDetector()
    data, _, _ = qcd.detectAndDecode(img)
    return data if data else None


def extract_address_from_qr_content(content: str) -> tuple[str | None, str]:
    """
    Extrae la dirección cripto del contenido decodificado del QR.
    Retorna (dirección, tipo) donde tipo es 'bitcoin' o 'monero'.
    """
    content = content.strip()

    # BIP-21: bitcoin:ADDRESS?amount=...
    if content.lower().startswith("bitcoin:"):
        addr = content[8:].split("?")[0].strip()
        return addr, "bitcoin"

    # Monero URI: monero:ADDRESS
    if content.lower().startswith("monero:"):
        addr = content[7:].split("?")[0].strip()
        return addr, "monero"

    # Si es solo la dirección (sin prefijo URI)
    if BITCOIN_ADDRESS_PATTERN.match(content):
        return content, "bitcoin"
    if re.match(r"^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$", content):
        return content, "bitcoin"
    if re.match(r"^bc1[a-z0-9]{39,87}$", content, re.IGNORECASE):
        return content, "bitcoin"
    if MONERO_ADDRESS_PATTERN.match(content):
        return content, "monero"

    return content, "unknown"


def detect_address_type(address: str) -> str:
    """Detecta si la dirección es Bitcoin o Monero."""
    addr = address.strip()
    if re.match(r"^(bc1|[13]|bc1p)", addr, re.IGNORECASE) or re.match(
        r"^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$", addr
    ):
        return "bitcoin"
    if MONERO_ADDRESS_PATTERN.match(addr):
        return "monero"
    return "unknown"


def _lookup_bitcoin_blockchair(address: str) -> dict | None:
    """Intenta consultar Blockchair. Retorna None si falla."""
    url = f"https://api.blockchair.com/bitcoin/dashboards/address/{address}"
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if "data" not in data or address not in data["data"]:
            return None
        addr = data["data"][address]["address"]
        return {
            "balance_sat": addr.get("balance"),
            "balance_btc": addr.get("balance", 0) / 100_000_000,
            "received_btc": addr.get("received", 0) / 100_000_000,
            "sent_btc": addr.get("spent", 0) / 100_000_000,
            "tx_count": addr.get("transaction_count"),
            "labels": addr.get("tags", []) or [],
        }
    except requests.RequestException:
        return None


def _lookup_bitcoin_blockchain_info(address: str) -> dict | None:
    """Consulta blockchain.info como alternativa. Retorna None si falla."""
    url = f"https://blockchain.info/rawaddr/{address}?limit=0"
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        sat = 100_000_000
        return {
            "balance_sat": data.get("final_balance"),
            "balance_btc": data.get("final_balance", 0) / sat,
            "received_btc": data.get("total_received", 0) / sat,
            "sent_btc": data.get("total_sent", 0) / sat,
            "tx_count": data.get("n_tx"),
            "labels": [],
        }
    except requests.RequestException:
        return None


def lookup_bitcoin(address: str) -> dict:
    """
    Consulta información de una dirección Bitcoin.
    Usa Blockchair primero, blockchain.info como fallback.
    Intenta obtener etiquetas de WalletLabels si hay API key.
    """
    result = {
        "address": address,
        "type": "bitcoin",
        "balance_sat": None,
        "balance_btc": None,
        "received_btc": None,
        "sent_btc": None,
        "tx_count": None,
        "labels": [],
        "entity": None,
        "error": None,
    }

    data = _lookup_bitcoin_blockchair(address)
    if data is None:
        data = _lookup_bitcoin_blockchain_info(address)
    if data is None:
        result["error"] = "No se pudo obtener información (Blockchair y blockchain.info no disponibles)"
        return result

    result.update(data)

    # Intentar WalletLabels API si hay API key
    import os
    api_key = os.environ.get("WALLETLABELS_API_KEY")
    if api_key:
        try:
            label_url = f"https://api.walletlabels.xyz/api/bitcoin/label/{address}"
            label_resp = requests.get(label_url, params={"api_key": api_key}, timeout=10)
            if label_resp.ok:
                label_data = label_resp.json()
                if isinstance(label_data, dict):
                    name = label_data.get("name") or label_data.get("label")
                    label_type = label_data.get("type") or label_data.get("label_type")
                    if name:
                        result["labels"] = result.get("labels", []) + [name]
                    if label_type:
                        result["entity"] = label_type
        except Exception:
            pass

    return result


def lookup_monero(address: str) -> dict:
    """
    Monero NO permite rastrear propietarios por diseño.
    Solo informamos al usuario sobre esta limitación.
    """
    return {
        "address": address,
        "type": "monero",
        "balance": None,
        "error": None,
        "privacy_note": (
            "Monero está diseñado para ser privado e intrazable. "
            "No es posible determinar el propietario de una dirección desde la blockchain. "
            "Las transacciones usan firmas de anillo y direcciones ofuscadas. "
            "Ni siquiera organismos como Europol pueden rastrear Monero de forma estándar."
        ),
    }


def format_bitcoin_result(data: dict) -> str:
    """Formatea el resultado de Bitcoin para mostrar al usuario."""
    lines = [
        "=" * 60,
        "BITCOIN - Resultado de búsqueda",
        "=" * 60,
        f"Dirección: {data['address']}",
    ]
    if data["error"]:
        lines.append(f"Error: {data['error']}")
        return "\n".join(lines)

    lines.append(f"Balance: {data['balance_btc']:.8f} BTC")
    lines.append(f"Recibido (total): {data['received_btc']:.8f} BTC")
    lines.append(f"Enviado (total): {data['sent_btc']:.8f} BTC")
    lines.append(f"Transacciones: {data['tx_count']}")

    if data["labels"]:
        lines.append("")
        lines.append("Etiquetas / Entidad conocida:")
        for label in data["labels"]:
            lines.append(f"  - {label}")
        if data["entity"]:
            lines.append(f"  Tipo: {data['entity']}")
    else:
        lines.append("")
        lines.append(
            "Sin etiquetas: Esta dirección no está asociada a ninguna entidad conocida "
            "(exchange, servicio, etc.) en las bases de datos públicas."
        )
        lines.append(
            "La mayoría de direcciones Bitcoin son pseudo-anónimas y no tienen "
            "identidad verificable en la blockchain."
        )

    return "\n".join(lines)


def format_monero_result(data: dict) -> str:
    """Formatea el resultado de Monero."""
    lines = [
        "=" * 60,
        "MONERO - Resultado de búsqueda",
        "=" * 60,
        f"Dirección: {data['address']}",
        "",
        "⚠️  LIMITACIÓN POR DISEÑO",
        "",
        data["privacy_note"],
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Consulta información de direcciones Bitcoin o Monero (dirección o QR)"
    )
    parser.add_argument(
        "input",
        help="Dirección Bitcoin/Monero, o ruta a imagen con código QR",
    )
    parser.add_argument(
        "--walletlabels-key",
        help="API key de WalletLabels para etiquetas (o variable WALLETLABELS_API_KEY)",
        default=None,
    )
    args = parser.parse_args()

    input_val = args.input.strip()
    if args.walletlabels_key:
        import os
        os.environ["WALLETLABELS_API_KEY"] = args.walletlabels_key

    # Detectar si es archivo de imagen
    path = Path(input_val)
    if path.exists() and path.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"):
        content = decode_qr_from_image(str(path))
        if not content:
            print("No se pudo decodificar ningún código QR en la imagen.")
            sys.exit(1)
        address, detected_type = extract_address_from_qr_content(content)
        if not address or detected_type == "unknown":
            print(f"Contenido decodificado: {content[:100]}...")
            print("No se reconoció una dirección Bitcoin o Monero en el QR.")
            sys.exit(1)
    else:
        address = input_val
        detected_type = detect_address_type(address)
        if detected_type == "unknown":
            print("No se reconoció una dirección Bitcoin o Monero válida.")
            sys.exit(1)

    print(f"\nDirección detectada: {address}")
    print(f"Tipo: {detected_type}\n")

    if detected_type == "bitcoin":
        result = lookup_bitcoin(address)
        print(format_bitcoin_result(result))
    else:
        result = lookup_monero(address)
        print(format_monero_result(result))


if __name__ == "__main__":
    main()

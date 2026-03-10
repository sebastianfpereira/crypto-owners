# Crypto Address Lookup

Script en Python para consultar información de direcciones de billeteras **Bitcoin** y **Monero**, ya sea ingresando la dirección directamente o escaneando un código QR.

**Repositorio:** [github.com/sebastianfpereira/crypto-owners](https://github.com/sebastianfpereira/crypto-owners)

## Limitaciones importantes

### Bitcoin
- Las direcciones Bitcoin son **pseudo-anónimas**. La blockchain no almacena identidades reales.
- Solo es posible obtener "a quién pertenece" cuando la dirección ha sido **etiquetada** por servicios externos (exchanges como Binance/Coinbase, mixers, direcciones sancionadas OFAC, etc.).
- La mayoría de direcciones **no tienen identidad asociada** en bases de datos públicas.
- Este script consulta Blockchair (balance, transacciones) y opcionalmente WalletLabels (etiquetas de entidades conocidas).

### Monero
- **Por diseño de privacidad, NO es posible** determinar el propietario de una dirección Monero desde la blockchain.
- Monero usa firmas de anillo, direcciones ofuscadas y transacciones no trazables.
- Incluso organismos como Europol han reconocido que no pueden rastrear Monero de forma estándar.
- El script informa esta limitación cuando se consulta una dirección Monero.

## Instalación

```bash
cd crypto-owners
pip install -r requirements.txt
```

## Uso

### Por dirección directa

```bash
# Bitcoin
python crypto_lookup.py 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa

# Monero (mostrará la limitación de privacidad)
python crypto_lookup.py 4AdkPJoxn7JCbAts9...
```

### Por código QR

```bash
python crypto_lookup.py ruta/al/qr.png
```

Acepta imágenes en PNG, JPG, GIF, BMP, WebP.

### Etiquetas mejoradas (Bitcoin)

Para obtener etiquetas de entidades conocidas (exchanges, DeFi, etc.), puedes usar la API de [WalletLabels](https://walletlabels.xyz):

1. Regístrate y obtén una API key gratuita.
2. Pásala como variable de entorno o argumento:

```bash
export WALLETLABELS_API_KEY=tu_api_key
python crypto_lookup.py 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa
```

O:

```bash
python crypto_lookup.py 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa --walletlabels-key tu_api_key
```

## Ejemplo de salida (Bitcoin)

```
Dirección detectada: 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa
Tipo: bitcoin

============================================================
BITCOIN - Resultado de búsqueda
============================================================
Dirección: 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa
Balance: 68.12345678 BTC
Recibido (total): 68.12345678 BTC
Enviado (total): 0.00000000 BTC
Transacciones: 3

Etiquetas / Entidad conocida:
  - Satoshi Nakamoto (Genesis)
```

## Dependencias

- `requests` - Llamadas HTTP a APIs
- `opencv-python` - Decodificación de códigos QR
- `Pillow` - Soporte de imágenes

## APIs utilizadas

- **Blockchair** (Bitcoin): Intento principal. Sin API key para uso básico.
- **blockchain.info** (Bitcoin): Fallback automático si Blockchair no responde.
- **WalletLabels** (opcional): Requiere API key gratuita para etiquetas de entidades conocidas.

## Licencia

MIT

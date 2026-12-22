"""SDK Python para a API local do RICE.

O cliente se comunica com o rice-daemon por JSON-RPC 2.0 em socket Unix e usa
os contratos publicados em shared/contracts e shared/schemas.
"""

from rice_sdk.client import RiceClient, RiceError

__all__ = ["RiceClient", "RiceError"]
__version__ = "0.2.0"

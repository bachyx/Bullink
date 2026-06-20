"""
Bullink Campaign Bot - Wallet Provider
=======================================
Handles wallet connection and provider injection for browser automation.
Supports private key and mnemonic-based wallet generation.
"""

import json
from typing import Optional, Dict, Any
from eth_account import Account
from eth_account.hdaccount import generate_mnemonic, seed_from_mnemonic, key_from_seed
from web3 import Web3
from loguru import logger


class WalletProvider:
    """Ethereum wallet provider for Web3 interactions."""
    
    def __init__(self, private_key: Optional[str] = None, mnemonic: Optional[str] = None):
        self.account: Optional[Account] = None
        self.address: Optional[str] = None
        
        if private_key:
            self._load_from_private_key(private_key)
        elif mnemonic:
            self._load_from_mnemonic(mnemonic)
    
    def _load_from_private_key(self, private_key: str):
        """Load wallet from private key."""
        pk = private_key.strip()
        if pk.startswith("0x"):
            pk = pk[2:]
        self.account = Account.from_key(pk)
        self.address = self.account.address
        logger.info(f"Wallet loaded: {self.address}")
    
    def _load_from_mnemonic(self, mnemonic: str):
        """Load wallet from mnemonic phrase."""
        seed = seed_from_mnemonic(mnemonic.strip())
        private_key = key_from_seed(seed)
        self.account = Account.from_key(private_key)
        self.address = self.account.address
        logger.info(f"Wallet loaded from mnemonic: {self.address}")
    
    def sign_message(self, message: str) -> str:
        """Sign a message with the wallet."""
        if not self.account:
            raise ValueError("No wallet loaded")
        
        message_encoded = json.dumps({"message": message}).encode()
        signed = self.account.sign_message(message_encoded)
        return signed.signature.hex()
    
    def sign_typed_data(self, domain: Dict[str, Any], types: Dict[str, Any], value: Dict[str, Any]) -> str:
        """Sign typed data (EIP-712)."""
        if not self.account:
            raise ValueError("No wallet loaded")
        
        from eth_account.messages import encode_typed_data
        full_message = {
            "types": types,
            "primaryType": list(value.keys())[0] if value else "",
            "domain": domain,
            "message": value
        }
        encoded = encode_typed_data(full_message=full_message)
        signed = self.account.sign_message(encoded)
        return signed.signature.hex()
    
    def get_provider_script(self) -> str:
        """Generate JavaScript to inject as Ethereum provider in browser."""
        if not self.address:
            raise ValueError("No wallet loaded")
        
        return f"""
        (() => {{
            const provider = {{
                isMetaMask: true,
                isRainbow: true,
                chainId: '0x1',
                networkVersion: '1',
                selectedAddress: '{self.address}',
                _events: {{}},
                _requests: {{}},
                
                on(event, handler) {{
                    if (!this._events[event]) this._events[event] = [];
                    this._events[event].push(handler);
                }},
                
                removeListener(event, handler) {{
                    if (this._events[event]) {{
                        this._events[event] = this._events[event].filter(h => h !== handler);
                    }}
                }},
                
                emit(event, data) {{
                    if (this._events[event]) {{
                        this._events[event].forEach(handler => handler(data));
                    }}
                }},
                
                async request(args) {{
                    const {{ method, params }} = args;
                    
                    switch(method) {{
                        case 'eth_requestAccounts':
                        case 'eth_accounts':
                            return ['{self.address}'];
                            
                        case 'eth_chainId':
                            return this.chainId;
                            
                        case 'net_version':
                            return this.networkVersion;
                            
                        case 'eth_getBalance':
                            return '0x0';
                            
                        case 'personal_sign':
                        case 'eth_sign':
                            console.log('Sign request:', params);
                            return '0x' + '0'.repeat(130);
                            
                        case 'eth_signTypedData':
                        case 'eth_signTypedData_v1':
                        case 'eth_signTypedData_v2':
                        case 'eth_signTypedData_v3':
                        case 'eth_signTypedData_v4':
                            console.log('Typed data sign request:', params);
                            return '0x' + '0'.repeat(130);
                            
                        case 'eth_sendTransaction':
                            console.log('Transaction request:', params);
                            return '0x' + '0'.repeat(64);
                            
                        default:
                            console.log('Unhandled method:', method, params);
                            return null;
                    }}
                }},
                
                enable() {{
                    return this.request({{ method: 'eth_requestAccounts' }});
                }}
            }};
            
            window.ethereum = provider;
            
            // RainbowKit detection
            window.dispatchEvent(new Event('ethereum#initialized'));
            
            console.log('[BullinkBot] Wallet provider injected:', '{self.address}');
        }})();
        """
    
    @staticmethod
    def generate_wallet() -> tuple[str, str]:
        """Generate a new wallet and return (address, private_key)."""
        account = Account.create()
        return account.address, account.key.hex()
    
    @staticmethod
    def generate_mnemonic() -> str:
        """Generate a new mnemonic phrase."""
        return generate_mnemonic(12, "english")


class MultiWalletManager:
    """Manages multiple wallet accounts for the bot."""
    
    def __init__(self):
        self.wallets: list[WalletProvider] = []
    
    def add_wallet(self, private_key: Optional[str] = None, mnemonic: Optional[str] = None):
        """Add a wallet to the manager."""
        wallet = WalletProvider(private_key=private_key, mnemonic=mnemonic)
        self.wallets.append(wallet)
        return wallet
    
    def add_wallets_from_config(self, accounts: list[dict]):
        """Load multiple wallets from configuration."""
        for account in accounts:
            pk = account.get("private_key")
            mn = account.get("mnemonic")
            if pk or mn:
                self.add_wallet(private_key=pk, mnemonic=mn)
    
    def get_wallet(self, index: int = 0) -> Optional[WalletProvider]:
        """Get wallet by index."""
        if 0 <= index < len(self.wallets):
            return self.wallets[index]
        return None
    
    @property
    def count(self) -> int:
        """Number of wallets managed."""
        return len(self.wallets)

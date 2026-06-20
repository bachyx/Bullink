"""
Bullink Campaign Bot Configuration
====================================
Manages environment variables and bot settings.
"""

import os
from dataclasses import dataclass, field
from typing import List, Optional
from dotenv import load_dotenv

import utils

load_dotenv()


@dataclass
class BotConfig:
    """Bot configuration container."""
    
    # Wallet settings
    private_key: Optional[str] = field(default_factory=lambda: os.getenv("PRIVATE_KEY"))
    mnemonic: Optional[str] = field(default_factory=lambda: os.getenv("MNEMONIC"))
    
    # Feature toggles
    headless: bool = field(default_factory=lambda: os.getenv("HEADLESS", "true").lower() == "true")
    checkin_enabled: bool = field(default_factory=lambda: os.getenv("CHECKIN_ENABLED", "true").lower() == "true")
    tasks_enabled: bool = field(default_factory=lambda: os.getenv("TASKS_ENABLED", "true").lower() == "true")
    nft_mint_enabled: bool = field(default_factory=lambda: os.getenv("NFT_MINT_ENABLED", "false").lower() == "true")
    referral_check_enabled: bool = field(default_factory=lambda: os.getenv("REFERRAL_CHECK_ENABLED", "true").lower() == "true")
    
    # New feature toggles
    trade_enabled: bool = field(default_factory=lambda: os.getenv("TRADE_ENABLED", "true").lower() == "true")
    faucet_enabled: bool = field(default_factory=lambda: os.getenv("FAUCET_ENABLED", "true").lower() == "true")
    payment_enabled: bool = field(default_factory=lambda: os.getenv("PAYMENT_ENABLED", "true").lower() == "true")
    bridge_enabled: bool = field(default_factory=lambda: os.getenv("BRIDGE_ENABLED", "true").lower() == "true")
    staking_enabled: bool = field(default_factory=lambda: os.getenv("STAKING_ENABLED", "true").lower() == "true")
    auto_all_enabled: bool = field(default_factory=lambda: os.getenv("AUTO_ALL_ENABLED", "false").lower() == "true")
    
    # Trading settings
    trade_from_token: str = field(default_factory=lambda: os.getenv("TRADE_FROM_TOKEN", "BG"))
    trade_to_token: str = field(default_factory=lambda: os.getenv("TRADE_TO_TOKEN", "ETH"))
    trade_amount: str = field(default_factory=lambda: os.getenv("TRADE_AMOUNT", "0.001"))
    
    # Faucet settings
    faucet_token: str = field(default_factory=lambda: os.getenv("FAUCET_TOKEN", "BG"))
    
    # Payment settings
    payment_token: str = field(default_factory=lambda: os.getenv("PAYMENT_TOKEN", "BG"))
    payment_amount: str = field(default_factory=lambda: os.getenv("PAYMENT_AMOUNT", "0.001"))
    payment_recipient: Optional[str] = field(default_factory=lambda: os.getenv("PAYMENT_RECIPIENT"))
    
    # Bridge settings
    bridge_token: str = field(default_factory=lambda: os.getenv("BRIDGE_TOKEN", "BG"))
    bridge_amount: str = field(default_factory=lambda: os.getenv("BRIDGE_AMOUNT", "0.001"))
    bridge_target_chain: str = field(default_factory=lambda: os.getenv("BRIDGE_TARGET_CHAIN", "sepolia"))
    
    # Staking settings
    staking_action: str = field(default_factory=lambda: os.getenv("STAKING_ACTION", "stake"))
    staking_token: str = field(default_factory=lambda: os.getenv("STAKING_TOKEN", "BG"))
    staking_amount: str = field(default_factory=lambda: os.getenv("STAKING_AMOUNT", "0.001"))
    
    # Timing
    checkin_interval_hours: int = field(default_factory=lambda: int(os.getenv("CHECKIN_INTERVAL_HOURS", "24")))
    retry_delay_seconds: int = field(default_factory=lambda: int(os.getenv("RETRY_DELAY_SECONDS", "60")))
    max_retries: int = field(default_factory=lambda: int(os.getenv("MAX_RETRIES", "3")))
    
    # Browser
    browser_type: str = field(default_factory=lambda: os.getenv("BROWSER_TYPE", "chromium"))
    proxy: Optional[str] = field(default_factory=lambda: os.getenv("PROXY"))
    user_data_dir: Optional[str] = field(default_factory=lambda: os.getenv("USER_DATA_DIR", "./browser_data"))
    
    # API
    api_base_url: str = field(default_factory=lambda: os.getenv("API_BASE_URL", "https://www.bullone.ai"))
    request_timeout: int = field(default_factory=lambda: int(os.getenv("REQUEST_TIMEOUT", "120")))
    
    # Campaign
    campaign_url: str = "https://www.bullone.ai/campaign"
    min_bp_threshold: int = field(default_factory=lambda: int(os.getenv("MIN_BP_THRESHOLD", "0")))
    
    # Logging
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    log_file: Optional[str] = field(default_factory=lambda: os.getenv("LOG_FILE", "bullink_bot.log"))
    
    # Account rotation (for multi-account)
    accounts: List[dict] = field(default_factory=list)
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        if not self.private_key and not self.mnemonic:
            utils.warning("No PRIVATE_KEY or MNEMONIC set. Wallet connection will not work.", title="Config")
        
        # Parse multi-account from env if present
        accounts_json = os.getenv("ACCOUNTS_JSON")
        if accounts_json:
            import json
            try:
                self.accounts = json.loads(accounts_json)
            except json.JSONDecodeError:
                utils.warning("Invalid ACCOUNTS_JSON format", title="Config")
    
    @property
    def wallet_configured(self) -> bool:
        """Check if wallet credentials are configured."""
        return bool(self.private_key or self.mnemonic)


def load_config() -> BotConfig:
    """Load and return bot configuration."""
    return BotConfig()
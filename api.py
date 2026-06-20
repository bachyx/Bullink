"""
Bullink Campaign Bot - API Client
==================================
Handles direct API communication with BullOne campaign endpoints.
Provides session management and request handling.
"""

import json
import time
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
import httpx
from loguru import logger

from config import BotConfig


@dataclass
class CampaignStats:
    """Campaign statistics data class."""
    bp: int = 0
    streak: int = 0
    rank: Optional[int] = None
    referrals: int = 0
    wallet_address: Optional[str] = None
    twitter_bound: bool = False
    server_authenticated: bool = False


@dataclass
class TaskInfo:
    """Campaign task information."""
    id: str = ""
    title: str = ""
    description: str = ""
    category: str = ""  # "daily" or "one_time"
    reward_bp: int = 0
    status: str = ""  # "available", "claim", "done", "unavailable"
    completed: bool = False
    claimed: bool = False


@dataclass
class TradeResult:
    """Spot trade result."""
    success: bool = False
    tx_hash: str = ""
    message: str = ""


@dataclass
class FaucetResult:
    """Faucet claim result."""
    success: bool = False
    amount: str = ""
    token: str = ""
    message: str = ""


@dataclass
class PaymentResult:
    """Payment result."""
    success: bool = False
    tx_hash: str = ""
    amount: str = ""
    token: str = ""
    message: str = ""


@dataclass
class BridgeResult:
    """Bridge result."""
    success: bool = False
    tx_hash: str = ""
    source_chain: str = ""
    target_chain: str = ""
    amount: str = ""
    message: str = ""


@dataclass
class StakingResult:
    """Staking result."""
    success: bool = False
    tx_hash: str = ""
    amount: str = ""
    token: str = ""
    message: str = ""


@dataclass
class CheckInResult:
    """Daily check-in result."""
    success: bool = False
    points_earned: int = 0
    current_streak: int = 0
    message: str = ""
    already_checked_in: bool = False


@dataclass
class LeaderboardEntry:
    """Leaderboard entry data."""
    rank: int = 0
    wallet: str = ""
    bp: int = 0
    referrals: int = 0


class BullOneAPI:
    """API client for BullOne campaign endpoints."""
    
    def __init__(self, config: BotConfig):
        self.config = config
        self.client = httpx.Client(
            timeout=config.request_timeout,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate",
                "Origin": "https://www.bullone.ai",
                "Referer": "https://www.bullone.ai/campaign",
            }
        )
        self.wallet_address: Optional[str] = None
        self.auth_token: Optional[str] = None
        self.nonce: Optional[str] = None
        
        if config.proxy:
            self.client.proxies = {"https": config.proxy}
    
    def set_wallet(self, address: str):
        """Set the active wallet address."""
        self.wallet_address = address
        logger.info(f"API client wallet set: {address}")
    
    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make an HTTP request to the API."""
        url = f"{self.config.api_base_url}{endpoint}"
        
        headers = kwargs.pop("headers", {})
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        
        def safe_text(response) -> str:
            """Safely decode response body to text."""
            try:
                raw = response.content[:500]
                if b'\x00' in raw or len(raw) > 0 and raw[0] < 0x09:
                    return f"<status {response.status_code}, binary body>"
                text = raw.decode("utf-8", errors="replace")[:200]
                if len(text.strip()) < 3:
                    return f"<status {response.status_code}, empty body>"
                cleaned = "".join(ch for ch in text if ch.isprintable() or ch.isspace())[:100]
                if len(cleaned.strip()) < 3:
                    return f"<status {response.status_code}, garbled body>"
                return cleaned.strip()
            except Exception:
                return f"<status {response.status_code}, unreadable body>"
        
        def unwrap_json(body: Dict[str, Any]) -> Dict[str, Any]:
            """Unwrap BullOne API envelope {ok,data,error}."""
            if not isinstance(body, dict):
                return body
            if "ok" in body:
                if body.get("ok") is True and "data" in body:
                    return body["data"]
                if body.get("ok") is False and "error" in body:
                    err = body["error"]
                    msg = err.get("message", "API error") if isinstance(err, dict) else str(err)
                    return {"error": True, "message": msg}
            return body
        
        try:
            response = self.client.request(method, url, headers=headers, **kwargs)
            response.raise_for_status()
            
            if response.status_code == 204:
                return {}
            
            # Detect HTML rewrite (endpoint doesn't exist)
            ctype = response.headers.get("content-type", "").lower()
            body_preview = response.text[:60].lower()
            if "text/html" in ctype and ("<!doctype html" in body_preview or "<html" in body_preview):
                logger.debug(f"Endpoint {endpoint} returned HTML rewrite")
                return {"error": True, "status_code": 404, "message": "Endpoint unavailable (season ended)"}
            
            try:
                raw = response.json()
                return unwrap_json(raw)
            except (json.JSONDecodeError, UnicodeDecodeError):
                return {"text": safe_text(response)}
                
        except httpx.HTTPStatusError as e:
            text = safe_text(e.response)
            sc = e.response.status_code
            if sc == 404:
                logger.debug(f"Endpoint not available: {method} {endpoint}")
            elif sc == 401:
                logger.debug(f"Auth required: {method} {endpoint}")
            else:
                logger.error(f"HTTP error {sc}: {text}")
            return {"error": True, "status_code": sc, "message": f"HTTP {sc}"}
        except httpx.RequestError as e:
            logger.error(f"Request error: {e}")
            return {"error": True, "message": str(e)}
    
    def get_campaign_data(self) -> Dict[str, Any]:
        """Get general campaign data."""
        return self._request("GET", "/api/campaign")
    
    def get_campaign_stats(self) -> Optional[CampaignStats]:
        """Get campaign profile for the connected wallet."""
        if not self.wallet_address:
            logger.error("No wallet address set")
            return None
        
        data = self._request("GET", f"/api/campaign/profile?walletAddress={self.wallet_address}")
        
        if "error" in data:
            return None
        
        profile = data.get("profile", data)
        if not isinstance(profile, dict):
            return None
        
        return CampaignStats(
            bp=profile.get("points", 0),
            streak=0,
            rank=None,
            referrals=0,
            wallet_address=profile.get("walletAddress", self.wallet_address),
            twitter_bound=profile.get("twitterBound", False),
            server_authenticated=data.get("server_authenticated", False)
        )
    
    def check_in(self) -> CheckInResult:
        """Perform daily check-in."""
        if not self.wallet_address:
            return CheckInResult(success=False, message="No wallet connected")
        
        data = self._request("POST", "/api/campaign/checkin", json={
            "address": self.wallet_address
        })
        
        if "error" in data or "success" not in data:
            error_msg = data.get("message", "Unknown error")
            already = "already" in error_msg.lower() or "duplicate" in error_msg.lower()
            return CheckInResult(
                success=False,
                message=error_msg,
                already_checked_in=already
            )
        
        return CheckInResult(
            success=data.get("success", False),
            points_earned=data.get("points_earned", 0),
            current_streak=data.get("current_streak", 0),
            message=data.get("message", "Check-in completed")
        )
    
    def get_tasks(self) -> List[TaskInfo]:
        """Get available tasks."""
        if not self.wallet_address:
            return []
        
        data = self._request("GET", f"/api/campaign/tasks?walletAddress={self.wallet_address}")
        
        if "error" in data:
            return []
        
        tasks = []
        for task_data in data.get("tasks", []):
            tasks.append(TaskInfo(
                id=task_data.get("id", ""),
                title=task_data.get("title", ""),
                description=task_data.get("description", ""),
                category=task_data.get("category", ""),
                reward_bp=task_data.get("reward_bp", 0),
                status=task_data.get("status", ""),
                completed=task_data.get("completed", False),
                claimed=task_data.get("claimed", False)
            ))
        
        return tasks
    
    def claim_task(self, task_id: str) -> Dict[str, Any]:
        """Claim a task reward."""
        if not self.wallet_address:
            return {"error": True, "message": "No wallet connected"}
        
        return self._request("POST", "/api/campaign/tasks/claim", json={
            "address": self.wallet_address,
            "task_id": task_id
        })
    
    def get_leaderboard(self) -> List[LeaderboardEntry]:
        """Get campaign leaderboard."""
        data = self._request("GET", "/api/campaign/leaderboard")
        
        if "error" in data:
            return []
        
        entries = []
        for entry in data.get("top", []):
            entries.append(LeaderboardEntry(
                rank=entry.get("rank", 0),
                wallet=entry.get("walletAddress", ""),
                bp=entry.get("points", 0),
                referrals=entry.get("referrals", 0)
            ))
        
        return entries
    
    def get_referrals(self) -> Dict[str, Any]:
        """Get referral information."""
        if not self.wallet_address:
            return {"error": True, "message": "No wallet connected"}
        
        return self._request("GET", f"/api/campaign/referrals?walletAddress={self.wallet_address}")
    
    def get_invite_link(self) -> Optional[str]:
        """Get referral invite link."""
        if not self.wallet_address:
            return None
        
        data = self._request("GET", f"/api/campaign/invite?walletAddress={self.wallet_address}")
        return data.get("invite_link") or data.get("inviteLink") or data.get("link")
    
    def authenticate_wallet(self, signature: str, message: str) -> bool:
        """Authenticate wallet with server signature."""
        if not self.wallet_address:
            return False
        
        data = self._request("POST", "/api/campaign/auth", json={
            "address": self.wallet_address,
            "signature": signature,
            "message": message
        })
        
        if "error" in data:
            logger.error(f"Authentication failed: {data.get('message')}")
            return False
        
        self.auth_token = data.get("token")
        logger.info("Wallet authenticated successfully")
        return True
    
    def get_auth_nonce(self) -> Optional[str]:
        """Get authentication nonce from server."""
        if not self.wallet_address:
            return None
        
        data = self._request("GET", f"/api/campaign/auth/nonce?address={self.wallet_address}")
        self.nonce = data.get("nonce")
        return self.nonce
    
    def mint_nft(self) -> Dict[str, Any]:
        """Mint campaign NFT."""
        if not self.wallet_address:
            return {"error": True, "message": "No wallet connected"}
        
        return self._request("POST", "/api/campaign/mint", json={
            "address": self.wallet_address
        })
    
    def trade_spot(self, from_token: str = "BG", to_token: str = "ETH", amount: str = "0.001") -> TradeResult:
        """Execute a spot trade."""
        if not self.wallet_address:
            return TradeResult(success=False, message="No wallet connected")
        
        data = self._request("POST", "/api/campaign/trade", json={
            "address": self.wallet_address,
            "from_token": from_token,
            "to_token": to_token,
            "amount": amount
        })
        
        if "error" in data or "success" not in data:
            return TradeResult(success=False, message=data.get("message", "Trade failed"))
        
        return TradeResult(
            success=data.get("success", False),
            tx_hash=data.get("tx_hash", ""),
            message=data.get("message", "Trade executed")
        )
    
    def claim_faucet(self, token: str = "BG") -> FaucetResult:
        """Claim faucet tokens."""
        if not self.wallet_address:
            return FaucetResult(success=False, message="No wallet connected")
        
        data = self._request("POST", "/api/campaign/faucet", json={
            "address": self.wallet_address,
            "token": token
        })
        
        if "error" in data or "success" not in data:
            msg = data.get("message", "Faucet claim failed")
            return FaucetResult(success=False, message=msg)
        
        return FaucetResult(
            success=data.get("success", False),
            amount=data.get("amount", ""),
            token=data.get("token", token),
            message=data.get("message", "Faucet claimed")
        )
    
    def payment(self, token: str = "BG", amount: str = "0.001", recipient: Optional[str] = None) -> PaymentResult:
        """Execute a payment transaction."""
        if not self.wallet_address:
            return PaymentResult(success=False, message="No wallet connected")
        
        payload = {
            "address": self.wallet_address,
            "token": token,
            "amount": amount
        }
        if recipient:
            payload["recipient"] = recipient
        
        data = self._request("POST", "/api/campaign/payment", json=payload)
        
        if "error" in data or "success" not in data:
            return PaymentResult(success=False, message=data.get("message", "Payment failed"))
        
        return PaymentResult(
            success=data.get("success", False),
            tx_hash=data.get("tx_hash", ""),
            amount=data.get("amount", amount),
            token=data.get("token", token),
            message=data.get("message", "Payment executed")
        )
    
    def bridge(self, token: str = "BG", amount: str = "0.001", target_chain: str = "sepolia") -> BridgeResult:
        """Bridge tokens to another chain."""
        if not self.wallet_address:
            return BridgeResult(success=False, message="No wallet connected")
        
        data = self._request("POST", "/api/campaign/bridge", json={
            "address": self.wallet_address,
            "token": token,
            "amount": amount,
            "target_chain": target_chain
        })
        
        if "error" in data or "success" not in data:
            return BridgeResult(success=False, message=data.get("message", "Bridge failed"))
        
        return BridgeResult(
            success=data.get("success", False),
            tx_hash=data.get("tx_hash", ""),
            source_chain=data.get("source_chain", ""),
            target_chain=data.get("target_chain", target_chain),
            amount=data.get("amount", amount),
            message=data.get("message", "Bridge initiated")
        )
    
    def staking(self, action: str = "stake", token: str = "BG", amount: str = "0.001") -> StakingResult:
        """Execute staking or unstaking."""
        if not self.wallet_address:
            return StakingResult(success=False, message="No wallet connected")
        
        data = self._request("POST", "/api/campaign/staking", json={
            "address": self.wallet_address,
            "action": action,
            "token": token,
            "amount": amount
        })
        
        if "error" in data or "success" not in data:
            return StakingResult(success=False, message=data.get("message", "Staking failed"))
        
        return StakingResult(
            success=data.get("success", False),
            tx_hash=data.get("tx_hash", ""),
            amount=data.get("amount", amount),
            token=data.get("token", token),
            message=data.get("message", f"Staking {action} executed")
        )
    
    def close(self):
        """Close the HTTP client."""
        self.client.close()

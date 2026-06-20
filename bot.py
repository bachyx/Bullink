"""
Bullink Campaign Bot - Main Automation
=======================================
Core bot logic for browser automation and campaign task execution.
"""

import asyncio
import time
import random
import os
from datetime import datetime, timedelta
from typing import Optional, List

from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from loguru import logger

from config import BotConfig
from wallet import WalletProvider, MultiWalletManager
from api import (
    BullOneAPI, CampaignStats, TaskInfo, CheckInResult,
    TradeResult, FaucetResult, PaymentResult, BridgeResult, StakingResult
)


class BullinkBot:
    """Main campaign automation bot."""
    
    def __init__(self, config: BotConfig):
        self.config = config
        self.wallet_manager = MultiWalletManager()
        self.api = BullOneAPI(config)
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.current_wallet: Optional[WalletProvider] = None
        self.stats: Optional[CampaignStats] = None
        self.last_checkin: Optional[datetime] = None
        self.running = False
        
        # Initialize wallets
        if config.accounts:
            self.wallet_manager.add_wallets_from_config(config.accounts)
            if self.wallet_manager.count > 0:
                self.current_wallet = self.wallet_manager.get_wallet(0)
                self.api.set_wallet(self.current_wallet.address)
        elif config.private_key:
            wallet = self.wallet_manager.add_wallet(private_key=config.private_key)
            self.current_wallet = wallet
            self.api.set_wallet(wallet.address)
        elif config.mnemonic:
            wallet = self.wallet_manager.add_wallet(mnemonic=config.mnemonic)
            self.current_wallet = wallet
            self.api.set_wallet(wallet.address)
    
    async def start(self):
        """Start the bot and initialize browser."""
        logger.info("Starting Bullink Campaign Bot...")
        
        try:
            playwright = await async_playwright().start()
            
            # Browser launch options
            browser_options = {
                "headless": self.config.headless,
                "args": [
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-software-rasterizer",
                    "--disable-extensions",
                    "--disable-background-networking",
                    "--disable-background-timer-throttling",
                    "--disable-renderer-backgrounding",
                    "--memory-pressure-off",
                ]
            }
            
            if self.config.browser_type == "chromium":
                browser = playwright.chromium
            elif self.config.browser_type == "firefox":
                browser = playwright.firefox
            else:
                browser = playwright.webkit
            
            # Proxy configuration
            if self.config.proxy:
                browser_options["proxy"] = {"server": self.config.proxy}
            
            # Launch browser
            self.browser = await browser.launch(**browser_options)
            
            # Context configuration
            context_options = {
                "viewport": {"width": 1920, "height": 1080},
                "user_agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                "locale": "en-US",
                "timezone_id": "UTC",
            }
            
            if self.config.user_data_dir:
                state_path = f"{self.config.user_data_dir}/state.json"
                if os.path.exists(state_path):
                    context_options["storage_state"] = state_path
                else:
                    logger.debug(f"Storage state not found at {state_path}, starting fresh session")
            
            self.context = await self.browser.new_context(**context_options)
            
            # Grant permissions
            await self.context.grant_permissions(["clipboard-read", "clipboard-write"])
            
            self.page = await self.context.new_page()
            
            # Set default timeout
            self.page.set_default_timeout(30000)
            
            logger.info(f"Browser started: {self.config.browser_type} (headless={self.config.headless})")
        except Exception as e:
            logger.warning(f"Browser could not start (running API-only): {e}")
            self.browser = None
            self.context = None
            self.page = None
    
    async def inject_wallet(self, wallet: Optional[WalletProvider] = None):
        """Inject wallet provider into the page."""
        if not self.page:
            logger.info("Browser not available, skipping wallet injection (API-only mode)")
            return False
        
        wallet = wallet or self.current_wallet
        if not wallet:
            logger.error("No wallet available for injection")
            return False
        
        provider_script = wallet.get_provider_script()
        
        try:
            await self.page.add_init_script(provider_script)
            logger.info(f"Wallet provider injected: {wallet.address}")
            return True
        except Exception as e:
            logger.error(f"Failed to inject wallet: {e}")
            return False
    
    async def navigate_to_campaign(self):
        """Navigate to the campaign page."""
        if not self.page:
            logger.debug("Browser not available, skipping navigation (API-only mode)")
            return False
        
        try:
            await self.page.goto(self.config.campaign_url, wait_until="domcontentloaded")
            logger.info("Navigated to campaign page")
            
            # Wait for page to be ready
            await asyncio.sleep(2)
            
            return True
        except Exception as e:
            logger.error(f"Failed to navigate: {e}")
            return False
    
    async def connect_wallet(self, wallet: Optional[WalletProvider] = None):
        """Connect wallet on the campaign page."""
        wallet = wallet or self.current_wallet
        if not wallet:
            logger.error("No wallet configured")
            return False
        
        self.current_wallet = wallet
        self.api.set_wallet(wallet.address)
        
        if not self.page:
            logger.debug("Browser not available, wallet connected via API only")
            return True
        
        # Inject the wallet provider
        await self.inject_wallet(wallet)
        
        try:
            # Refresh page after injection
            await self.page.reload(wait_until="domcontentloaded")
            await asyncio.sleep(2)
            
            # Click connect wallet button
            connect_buttons = await self.page.query_selector_all(
                'button:has-text("Connect Wallet")'
            )
            
            for btn in connect_buttons:
                try:
                    visible = await btn.is_visible()
                    if visible:
                        await btn.click()
                        logger.info("Clicked Connect Wallet button")
                        await asyncio.sleep(2)
                        break
                except:
                    continue
            
            # Click on "MetaMask" or wallet option in RainbowKit modal
            try:
                metamask_option = await self.page.wait_for_selector(
                    '[data-testid="rk-wallet-option-metaMask"], '
                    'button:has-text("MetaMask")',
                    timeout=5000
                )
                if metamask_option:
                    await metamask_option.click()
                    logger.info("Selected MetaMask option")
                    await asyncio.sleep(2)
            except:
                logger.warning("MetaMask option not found, may auto-connect")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect wallet: {e}")
            return False
    
    async def perform_checkin(self) -> CheckInResult:
        """Perform daily check-in."""
        if not self.config.checkin_enabled:
            logger.info("Check-in disabled in config")
            return CheckInResult(success=False, message="Check-in disabled")
        
        logger.info("Attempting daily check-in...")
        
        try:
            # Navigate to campaign
            await self.navigate_to_campaign()
            
            # Try API method first
            result = self.api.check_in()
            
            if result.success:
                logger.success(
                    f"Daily check-in successful! +{result.points_earned} BP, "
                    f"Streak: {result.current_streak}d"
                )
                self.last_checkin = datetime.utcnow()
                return result
            
            if result.already_checked_in:
                logger.info("Already checked in today")
                self.last_checkin = datetime.utcnow()
                return result
            
            # If API endpoint simply does not exist (S1 ended), skip browser retry
            if "HTTP 404" in result.message or "not available" in result.message.lower() or "unavailable" in result.message.lower():
                logger.info("Check-in endpoint unavailable (season ended)")
                return CheckInResult(
                    success=False,
                    message="Check-in unavailable (season ended)",
                    already_checked_in=False
                )
            
            # For other API errors, try browser fallback
            logger.debug("API check-in failed, trying browser automation...")
            return await self._checkin_browser()
            
        except Exception as e:
            logger.error(f"Check-in failed: {e}")
            return CheckInResult(success=False, message=str(e))
    
    async def _checkin_browser(self) -> CheckInResult:
        """Browser-based check-in fallback."""
        if not self.page:
            logger.debug("Browser not available, skipping browser check-in")
            return CheckInResult(success=False, message="Browser not available")
        
        try:
            # Find and click check-in button
            checkin_button = await self.page.wait_for_selector(
                'button:has-text("Check In")',
                timeout=10000
            )
            
            if not checkin_button:
                return CheckInResult(success=False, message="Check-in button not found")
            
            await checkin_button.click()
            await asyncio.sleep(3)
            
            # Check for success toast/notification
            page_text = await self.page.content()
            
            if "Checked in" in page_text or "+" in page_text and "BP" in page_text:
                logger.success("Browser check-in successful")
                self.last_checkin = datetime.utcnow()
                return CheckInResult(success=True, message="Checked in via browser")
            
            if "Already checked" in page_text or "already" in page_text.lower():
                logger.info("Already checked in today (browser)")
                self.last_checkin = datetime.utcnow()
                return CheckInResult(success=False, already_checked_in=True)
            
            return CheckInResult(success=False, message="Unknown browser check-in result")
            
        except Exception as e:
            logger.error(f"Browser check-in failed: {e}")
            return CheckInResult(success=False, message=str(e))
    
    async def claim_tasks(self) -> List[dict]:
        """Claim available task rewards."""
        if not self.config.tasks_enabled:
            return []
        
        logger.info("Checking available tasks...")
        
        results = []
        tasks = self.api.get_tasks()
        
        for task in tasks:
            if task.status == "claim" and not task.claimed:
                logger.info(f"Claiming task: {task.title} (+{task.reward_bp} BP)")
                
                result = self.api.claim_task(task.id)
                results.append({
                    "task": task.title,
                    "result": result
                })
                
                if "error" not in result:
                    logger.success(f"Task claimed: {task.title}")
                else:
                    logger.info(f"Task claim skipped: {result.get('message')}")
                
                await asyncio.sleep(random.uniform(1, 3))
        
        if not results:
            logger.info("No tasks available")
        
        return results
    
    async def mint_nft(self) -> dict:
        """Mint campaign NFT."""
        if not self.config.nft_mint_enabled:
            logger.info("NFT mint disabled in config")
            return {"skipped": True}
        
        logger.info("Attempting NFT mint...")
        
        result = self.api.mint_nft()
        
        if "error" not in result:
            logger.success("NFT mint initiated")
        else:
            logger.error(f"NFT mint failed: {result.get('message')}")
        
        return result
    
    async def update_stats(self) -> Optional[CampaignStats]:
        """Update and return current campaign stats."""
        self.stats = self.api.get_campaign_stats()
        
        if self.stats:
            logger.info(
                f"Profile: {self.stats.bp} BP | "
                f"Twitter: {'Bound' if self.stats.twitter_bound else 'Unbound'}"
            )
        else:
            logger.warning("Could not fetch profile")
        
        return self.stats
    
    async def show_leaderboard(self, top_n: int = 10):
        """Display campaign leaderboard."""
        entries = self.api.get_leaderboard()
        if not entries:
            logger.info("Leaderboard is empty")
            return
        
        logger.info(f"Top {min(top_n, len(entries))} Campaign Leaders")
        for entry in entries[:top_n]:
            wallet_short = entry.wallet[:8] + "..." + entry.wallet[-4:] if len(entry.wallet) > 12 else entry.wallet
            logger.info(
                f"Rank {entry.rank}: {wallet_short} | "
                f"{entry.bp} BP | {entry.referrals} Referrals"
            )
    
    async def print_invite_link(self):
        """Print referral invite link."""
        invite_link = self.api.get_invite_link()
        if invite_link:
            logger.info(f"Invite link: {invite_link}")
        else:
            logger.info("Invite link unavailable")
    
    async def run_once(self):
        """Execute one full cycle of bot actions."""
        if not self.current_wallet:
            if self.wallet_manager.count > 0:
                self.current_wallet = self.wallet_manager.get_wallet(0)
                self.api.set_wallet(self.current_wallet.address)
            else:
                logger.error("No wallet configured")
                return
        
        logger.info(f"Running cycle for wallet: {self.current_wallet.address}")
        
        # Update stats first
        await self.update_stats()
        
        # Check-in
        if self.config.checkin_enabled:
            checkin_result = await self.perform_checkin()
            if checkin_result.success or checkin_result.already_checked_in:
                logger.info(f"Check-in status: {checkin_result.message}")
        
        # Claim tasks
        if self.config.tasks_enabled:
            await self.claim_tasks()
        
        # Update stats after actions
        await self.update_stats()
        
        # Print invite link
        if self.config.referral_check_enabled:
            await self.print_invite_link()
    
    async def run_scheduled(self):
        """Run bot in scheduled loop."""
        self.running = True
        
        while self.running:
            try:
                await self.run_once()
                
                # Calculate next run time
                next_run = datetime.utcnow() + timedelta(hours=self.config.checkin_interval_hours)
                logger.info(f"Next run scheduled at: {next_run.isoformat()}")
                
                # Wait until next run
                while datetime.utcnow() < next_run and self.running:
                    await asyncio.sleep(60)
                    
            except Exception as e:
                logger.error(f"Cycle error: {e}")
                await asyncio.sleep(self.config.retry_delay_seconds)
    
    async def run_multi_account(self):
        """Run bot for all configured wallets."""
        self.running = True
        
        while self.running:
            for i in range(self.wallet_manager.count):
                try:
                    wallet = self.wallet_manager.get_wallet(i)
                    self.current_wallet = wallet
                    self.api.set_wallet(wallet.address)
                    
                    await self.run_once()
                    
                    # Small delay between accounts
                    await asyncio.sleep(random.uniform(5, 15))
                    
                except Exception as e:
                    logger.error(f"Account {i} error: {e}")
                    continue
            
            # Wait for next cycle
            next_run = datetime.utcnow() + timedelta(hours=self.config.checkin_interval_hours)
            logger.info(f"Next multi-account cycle at: {next_run.isoformat()}")
            
            while datetime.utcnow() < next_run and self.running:
                await asyncio.sleep(60)
    
    async def stop(self):
        """Stop the bot and cleanup."""
        self.running = False
        logger.info("Stopping bot...")
        
        try:
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            self.api.close()
            logger.info("Cleanup complete")
        except Exception as e:
            logger.error(f"Cleanup error: {e}")
    
    async def emergency_stop(self):
        """Emergency stop without waiting."""
        self.running = False
        logger.warning("Emergency stop triggered")
        try:
            if self.browser:
                await self.browser.close()
            self.api.close()
        except:
            pass
    
    # ------------------------------------------------------------------
    # New campaign automation features
    # ------------------------------------------------------------------
    
    async def perform_trade(self) -> TradeResult:
        """Execute spot trade on the platform."""
        if not self.config.trade_enabled:
            logger.info("Trade disabled in config")
            return TradeResult(success=False, message="Trade disabled")
        
        logger.info(
            f"Attempting spot trade: {self.config.trade_from_token} -> "
            f"{self.config.trade_to_token} ({self.config.trade_amount})"
        )
        
        try:
            result = self.api.trade_spot(
                from_token=self.config.trade_from_token,
                to_token=self.config.trade_to_token,
                amount=self.config.trade_amount
            )
            
            if result.success:
                logger.success(
                    f"Trade executed! {self.config.trade_from_token} -> "
                    f"{self.config.trade_to_token}, tx: {result.tx_hash}"
                )
            else:
                logger.warning(f"Trade failed: {result.message}")
            
            return result
        except Exception as e:
            logger.error(f"Trade error: {e}")
            return TradeResult(success=False, message=str(e))
    
    async def perform_faucet(self) -> FaucetResult:
        """Claim faucet tokens."""
        if not self.config.faucet_enabled:
            logger.info("Faucet disabled in config")
            return FaucetResult(success=False, message="Faucet disabled")
        
        logger.info(f"Claiming faucet: {self.config.faucet_token}")
        
        try:
            result = self.api.claim_faucet(token=self.config.faucet_token)
            
            if result.success:
                logger.success(
                    f"Faucet claimed! +{result.amount} {result.token}"
                )
            else:
                already = "already" in result.message.lower() or "limit" in result.message.lower()
                if already:
                    logger.info(f"Faucet already claimed / limit reached: {result.message}")
                else:
                    logger.warning(f"Faucet claim failed: {result.message}")
            
            return result
        except Exception as e:
            logger.error(f"Faucet error: {e}")
            return FaucetResult(success=False, message=str(e))
    
    async def perform_payment(self) -> PaymentResult:
        """Execute a payment transaction."""
        if not self.config.payment_enabled:
            logger.info("Payment disabled in config")
            return PaymentResult(success=False, message="Payment disabled")
        
        logger.info(
            f"Executing payment: {self.config.payment_amount} "
            f"{self.config.payment_token}"
        )
        
        try:
            result = self.api.payment(
                token=self.config.payment_token,
                amount=self.config.payment_amount,
                recipient=self.config.payment_recipient
            )
            
            if result.success:
                logger.success(
                    f"Payment sent! {result.amount} {result.token}, tx: {result.tx_hash}"
                )
            else:
                logger.warning(f"Payment failed: {result.message}")
            
            return result
        except Exception as e:
            logger.error(f"Payment error: {e}")
            return PaymentResult(success=False, message=str(e))
    
    async def perform_bridge(self) -> BridgeResult:
        """Bridge tokens to another chain."""
        if not self.config.bridge_enabled:
            logger.info("Bridge disabled in config")
            return BridgeResult(success=False, message="Bridge disabled")
        
        logger.info(
            f"Bridging {self.config.bridge_amount} {self.config.bridge_token} "
            f"-> {self.config.bridge_target_chain}"
        )
        
        try:
            result = self.api.bridge(
                token=self.config.bridge_token,
                amount=self.config.bridge_amount,
                target_chain=self.config.bridge_target_chain
            )
            
            if result.success:
                logger.success(
                    f"Bridge initiated! {result.amount} {result.token} -> "
                    f"{result.target_chain}, tx: {result.tx_hash}"
                )
            else:
                logger.warning(f"Bridge failed: {result.message}")
            
            return result
        except Exception as e:
            logger.error(f"Bridge error: {e}")
            return BridgeResult(success=False, message=str(e))
    
    async def perform_staking(self) -> StakingResult:
        """Execute staking or unstaking."""
        if not self.config.staking_enabled:
            logger.info("Staking disabled in config")
            return StakingResult(success=False, message="Staking disabled")
        
        logger.info(
            f"Staking action: {self.config.staking_action} "
            f"{self.config.staking_amount} {self.config.staking_token}"
        )
        
        try:
            result = self.api.staking(
                action=self.config.staking_action,
                token=self.config.staking_token,
                amount=self.config.staking_amount
            )
            
            if result.success:
                logger.success(
                    f"Staking {self.config.staking_action} executed! "
                    f"{result.amount} {result.token}, tx: {result.tx_hash}"
                )
            else:
                logger.warning(f"Staking failed: {result.message}")
            
            return result
        except Exception as e:
            logger.error(f"Staking error: {e}")
            return StakingResult(success=False, message=str(e))
    
    async def run_auto_all(self):
        """Run all automated features in one cycle."""
        if not self.current_wallet:
            if self.wallet_manager.count > 0:
                self.current_wallet = self.wallet_manager.get_wallet(0)
                self.api.set_wallet(self.current_wallet.address)
            else:
                logger.error("No wallet configured")
                return {}
        
        logger.info(f"Running FULL AUTO cycle for wallet: {self.current_wallet.address}")
        
        results = {
            "wallet": self.current_wallet.address,
            "timestamp": datetime.utcnow().isoformat(),
            "checkin": None,
            "tasks": [],
            "nft": None,
            "trade": None,
            "faucet": None,
            "payment": None,
            "bridge": None,
            "staking": None,
            "stats": None,
            "invite_link": None,
        }
        
        # Update stats first
        stats = await self.update_stats()
        results["stats"] = {
            "bp": stats.bp if stats else 0,
            "streak": stats.streak if stats else 0,
            "rank": stats.rank if stats else None,
            "referrals": stats.referrals if stats else 0,
        }
        
        # Check-in
        if self.config.checkin_enabled:
            checkin_result = await self.perform_checkin()
            results["checkin"] = {
                "success": checkin_result.success,
                "already_checked_in": checkin_result.already_checked_in,
                "points_earned": checkin_result.points_earned,
                "streak": checkin_result.current_streak,
                "message": checkin_result.message,
            }
            await asyncio.sleep(random.uniform(1, 3))
        
        # Claim tasks
        if self.config.tasks_enabled:
            task_results = await self.claim_tasks()
            results["tasks"] = task_results
            await asyncio.sleep(random.uniform(1, 3))
        
        # Trade
        if self.config.trade_enabled:
            trade_result = await self.perform_trade()
            results["trade"] = {
                "success": trade_result.success,
                "tx_hash": trade_result.tx_hash,
                "message": trade_result.message,
            }
            await asyncio.sleep(random.uniform(2, 5))
        
        # Faucet
        if self.config.faucet_enabled:
            faucet_result = await self.perform_faucet()
            results["faucet"] = {
                "success": faucet_result.success,
                "amount": faucet_result.amount,
                "token": faucet_result.token,
                "message": faucet_result.message,
            }
            await asyncio.sleep(random.uniform(2, 5))
        
        # Payment
        if self.config.payment_enabled:
            payment_result = await self.perform_payment()
            results["payment"] = {
                "success": payment_result.success,
                "tx_hash": payment_result.tx_hash,
                "amount": payment_result.amount,
                "token": payment_result.token,
                "message": payment_result.message,
            }
            await asyncio.sleep(random.uniform(2, 5))
        
        # Bridge
        if self.config.bridge_enabled:
            bridge_result = await self.perform_bridge()
            results["bridge"] = {
                "success": bridge_result.success,
                "tx_hash": bridge_result.tx_hash,
                "source_chain": bridge_result.source_chain,
                "target_chain": bridge_result.target_chain,
                "amount": bridge_result.amount,
                "message": bridge_result.message,
            }
            await asyncio.sleep(random.uniform(2, 5))
        
        # Staking
        if self.config.staking_enabled:
            staking_result = await self.perform_staking()
            results["staking"] = {
                "success": staking_result.success,
                "tx_hash": staking_result.tx_hash,
                "amount": staking_result.amount,
                "token": staking_result.token,
                "message": staking_result.message,
            }
            await asyncio.sleep(random.uniform(2, 5))
        
        # NFT mint (one-time, enabled only if explicitly set)
        if self.config.nft_mint_enabled:
            nft_result = await self.mint_nft()
            results["nft"] = nft_result
            await asyncio.sleep(random.uniform(1, 3))
        
        # Update stats after all actions
        await self.update_stats()
        
        # Invite link
        if self.config.referral_check_enabled:
            invite = self.api.get_invite_link()
            results["invite_link"] = invite
            if invite:
                logger.info(f"Invite link: {invite}")
        
        # Summary
        success_count = sum(
            1 for r in [
                results["checkin"],
                results["trade"],
                results["faucet"],
                results["payment"],
                results["bridge"],
                results["staking"],
            ]
            if r and r.get("success")
        )
        
        import utils
        utils.banner(
            [f"AUTO ALL cycle complete! {success_count}/6 actions succeeded"]
        )
        
        return results
    
    async def run_auto_scheduled(self):
        """Run all automated features in scheduled loop."""
        self.running = True
        
        while self.running:
            try:
                await self.run_auto_all()
                
                # Calculate next run time
                next_run = datetime.utcnow() + timedelta(hours=self.config.checkin_interval_hours)
                logger.info(f"Next AUTO ALL cycle at: {next_run.isoformat()}")
                
                # Wait until next run
                while datetime.utcnow() < next_run and self.running:
                    await asyncio.sleep(60)
                    
            except Exception as e:
                logger.error(f"AUTO ALL cycle error: {e}")
                await asyncio.sleep(self.config.retry_delay_seconds)

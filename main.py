"""
Bullink Campaign Bot - Entry Point
===================================
Main entry point for the BullOne campaign automation bot.

Usage:
    python main.py [command] [options]

Commands:
    run        Run the full automation loop (default)
    auto       Run all automated features at once (checkin, tasks, trade, faucet, payment, bridge, staking, nft)
    checkin    Perform only daily check-in
    stats      Show current campaign stats
    tasks      List and claim available tasks
    trade      Execute spot trade
    faucet     Claim faucet tokens
    payment    Execute payment
    bridge     Bridge tokens
    staking    Execute staking/unstaking
    nft        Mint campaign NFT
    wallet     Generate new wallet
    invite     Get referral invite link
    leaderboard  Show campaign leaderboard
    once       Run one cycle and exit

Examples:
    python main.py                            # Run scheduled bot
    python main.py auto                       # Run all features once
    python main.py once                       # Run one cycle
    python main.py checkin                    # Just check in
    python main.py trade                      # Execute trade only
    python main.py wallet                     # Generate wallet
    python main.py --headless=false once      # Run visible browser
"""

import sys
import asyncio
import argparse
import signal
import json

from loguru import logger

import utils
from config import load_config
from wallet import WalletProvider
from bot import BullinkBot
from api import BullOneAPI

# Configure logging
logger.remove()
logger.add(
    sys.stdout,
    level="INFO",
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
)


class SignalHandler:
    """Handles OS signals for graceful shutdown."""
    
    def __init__(self, bot: BullinkBot):
        self.bot = bot
        self.interrupted = False
    
    def setup(self):
        """Register signal handlers."""
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)
    
    def _handle_signal(self, signum, frame):
        """Handle shutdown signals."""
        if self.interrupted:
            logger.warning("Force exit...")
            sys.exit(1)
        
        self.interrupted = True
        logger.info(f"Signal {signum} received, shutting down gracefully...")
        
        # Schedule stop in event loop
        loop = asyncio.get_event_loop()
        loop.create_task(self.bot.stop())


async def cmd_run(args, bot: BullinkBot):
    """Run scheduled bot loop."""
    await bot.start()
    await bot.navigate_to_campaign()
    
    if not bot.current_wallet:
        logger.error("No wallet configured. Set PRIVATE_KEY or MNEMONIC in .env")
        await bot.stop()
        return
    
    await bot.connect_wallet()
    
    handler = SignalHandler(bot)
    handler.setup()
    
    if args.multi:
        await bot.run_multi_account()
    elif args.auto_all or bot.config.auto_all_enabled:
        await bot.run_auto_scheduled()
    else:
        await bot.run_scheduled()


async def cmd_once(args, bot: BullinkBot):
    """Run one cycle and exit."""
    await bot.start()
    await bot.navigate_to_campaign()
    
    if bot.current_wallet:
        await bot.connect_wallet()
    
    if args.auto_all:
        results = await bot.run_auto_all()
        utils.print_json_box(results, title="Cycle Results")
    else:
        await bot.run_once()
    
    await bot.stop()


async def cmd_checkin(args, bot: BullinkBot):
    """Perform daily check-in only."""
    await bot.start()
    
    if bot.current_wallet:
        await bot.connect_wallet()
        result = await bot.perform_checkin()
        utils.print_dict_box({
            "success": result.success,
            "points_earned": result.points_earned,
            "streak": result.current_streak,
            "already_checked_in": result.already_checked_in,
            "message": result.message
        }, title="Check-in Result")
    else:
        utils.error("No wallet configured")
    
    await bot.stop()


async def cmd_stats(args, bot: BullinkBot):
    """Show campaign stats."""
    api = BullOneAPI(bot.config)
    
    if bot.current_wallet:
        api.set_wallet(bot.current_wallet.address)
        stats = api.get_campaign_stats()
        
        if stats:
            data = {
                "wallet": stats.wallet_address,
                "bp": stats.bp,
                "twitter_bound": stats.twitter_bound,
                "server_authenticated": stats.server_authenticated,
            }
            # Legacy fields may be zero/None since profile endpoint no longer returns them
            if stats.streak:
                data["streak"] = stats.streak
            if stats.rank is not None:
                data["rank"] = stats.rank
            if stats.referrals:
                data["referrals"] = stats.referrals
            utils.print_dict_box(data, title="Campaign Stats")
        else:
            utils.error("Could not fetch profile")
    else:
        utils.error("No wallet configured")
    
    api.close()


async def cmd_tasks(args, bot: BullinkBot):
    """List available tasks."""
    api = BullOneAPI(bot.config)
    
    if bot.current_wallet:
        api.set_wallet(bot.current_wallet.address)
        tasks = api.get_tasks()
        
        lines = []
        for task in tasks:
            lines.append(f"[{task.status}] {task.title} (+{task.reward_bp} BP)")
            lines.append(f"  Category: {task.category}")
            lines.append(f"  Description: {task.description}")
            lines.append("")
        utils.print_box(lines, title=f"Tasks ({len(tasks)} found)")
    else:
        utils.error("No wallet configured")
    
    api.close()


async def cmd_nft(args, bot: BullinkBot):
    """Mint NFT."""
    await bot.start()
    
    if bot.current_wallet:
        await bot.connect_wallet()
        result = await bot.mint_nft()
        utils.print_json_box(result, title="NFT Mint")
    else:
        utils.error("No wallet configured")
    
    await bot.stop()


async def cmd_wallet(args):
    """Generate a new wallet."""
    address, private_key = WalletProvider.generate_wallet()
    mnemonic = WalletProvider.generate_mnemonic()
    
    utils.banner(
        [
            "  NEW WALLET GENERATED",
            "",
            f"  Address:    {address}",
            f"  Private Key: {private_key}",
            f"  Mnemonic:   {mnemonic}",
            "",
            "  WARNING: Save these credentials securely!",
        ]
    )
    
    if args.save:
        with open(".env", "a") as f:
            f.write(f"\n# Wallet generated on {__import__('datetime').datetime.now().isoformat()}\n")
            f.write(f"PRIVATE_KEY={private_key}\n")
            f.write(f"# MNEMONIC={mnemonic}\n")
        utils.success("Credentials appended to .env file")


async def cmd_invite(args, bot: BullinkBot):
    """Get referral invite link."""
    api = BullOneAPI(bot.config)
    
    if bot.current_wallet:
        api.set_wallet(bot.current_wallet.address)
        link = api.get_invite_link()
        
        if link:
            utils.info(f"Invite Link: {link}", title="Referral")
        else:
            utils.error("Could not retrieve invite link")
    else:
        utils.error("No wallet configured")
    
    api.close()


async def cmd_auto(args, bot: BullinkBot):
    """Run all automated features at once."""
    await bot.start()
    await bot.navigate_to_campaign()
    
    if bot.current_wallet:
        await bot.connect_wallet()
        results = await bot.run_auto_all()
        utils.print_json_box(results, title="Auto All Results")
    else:
        utils.error("No wallet configured")
    
    await bot.stop()


async def cmd_trade(args, bot: BullinkBot):
    """Execute spot trade only."""
    api = BullOneAPI(bot.config)
    
    if bot.current_wallet:
        api.set_wallet(bot.current_wallet.address)
        result = api.trade_spot(
            from_token=args.from_token or bot.config.trade_from_token,
            to_token=args.to_token or bot.config.trade_to_token,
            amount=args.amount or bot.config.trade_amount
        )
        utils.print_dict_box({
            "success": result.success,
            "tx_hash": result.tx_hash,
            "message": result.message,
        }, title="Trade Result")
    else:
        utils.error("No wallet configured")
    
    api.close()


async def cmd_faucet(args, bot: BullinkBot):
    """Claim faucet only."""
    api = BullOneAPI(bot.config)
    
    if bot.current_wallet:
        api.set_wallet(bot.current_wallet.address)
        result = api.claim_faucet(token=args.token or bot.config.faucet_token)
        utils.print_dict_box({
            "success": result.success,
            "amount": result.amount,
            "token": result.token,
            "message": result.message,
        }, title="Faucet Result")
    else:
        utils.error("No wallet configured")
    
    api.close()


async def cmd_payment(args, bot: BullinkBot):
    """Execute payment only."""
    api = BullOneAPI(bot.config)
    
    if bot.current_wallet:
        api.set_wallet(bot.current_wallet.address)
        result = api.payment(
            token=args.token or bot.config.payment_token,
            amount=args.amount or bot.config.payment_amount,
            recipient=args.recipient or bot.config.payment_recipient
        )
        utils.print_dict_box({
            "success": result.success,
            "tx_hash": result.tx_hash,
            "amount": result.amount,
            "token": result.token,
            "message": result.message,
        }, title="Payment Result")
    else:
        utils.error("No wallet configured")
    
    api.close()


async def cmd_bridge(args, bot: BullinkBot):
    """Bridge tokens only."""
    api = BullOneAPI(bot.config)
    
    if bot.current_wallet:
        api.set_wallet(bot.current_wallet.address)
        result = api.bridge(
            token=args.token or bot.config.bridge_token,
            amount=args.amount or bot.config.bridge_amount,
            target_chain=args.target_chain or bot.config.bridge_target_chain
        )
        utils.print_dict_box({
            "success": result.success,
            "tx_hash": result.tx_hash,
            "source_chain": result.source_chain,
            "target_chain": result.target_chain,
            "amount": result.amount,
            "message": result.message,
        }, title="Bridge Result")
    else:
        utils.error("No wallet configured")
    
    api.close()


async def cmd_staking(args, bot: BullinkBot):
    """Execute staking only."""
    api = BullOneAPI(bot.config)
    
    if bot.current_wallet:
        api.set_wallet(bot.current_wallet.address)
        result = api.staking(
            action=args.action or bot.config.staking_action,
            token=args.token or bot.config.staking_token,
            amount=args.amount or bot.config.staking_amount
        )
        utils.print_dict_box({
            "success": result.success,
            "tx_hash": result.tx_hash,
            "amount": result.amount,
            "token": result.token,
            "message": result.message,
        }, title="Staking Result")
    else:
        utils.error("No wallet configured")
    
    api.close()


async def cmd_leaderboard(args, bot: BullinkBot):
    """Show campaign leaderboard."""
    api = BullOneAPI(bot.config)
    entries = api.get_leaderboard()
    
    rows = []
    for entry in entries:
        wallet_short = entry.wallet[:20] + "..." + entry.wallet[-17:] if len(entry.wallet) > 40 else entry.wallet
        rows.append([str(entry.rank), wallet_short, str(entry.bp), str(entry.referrals)])
    utils.print_table_box(
        ["Rank", "Wallet", "BP", "Refs"],
        rows,
        title=f"Leaderboard - Top {len(entries)}"
    )
    
    api.close()


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Bullink Campaign Bot - Automate BullOne campaign tasks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                       Run scheduled bot loop
  python main.py once                  Run one cycle and exit
  python main.py --headless=false once Run with visible browser
  python main.py checkin               Perform daily check-in only
  python main.py stats                 Show current stats
  python main.py tasks                 List available tasks
  python main.py wallet                Generate new wallet
  python main.py leaderboard           Show leaderboard
  python main.py --multi run           Run multi-account mode
        """
    )
    
    parser.add_argument(
        "command",
        nargs="?",
        default="run",
        choices=[
            "run", "auto", "once",
            "checkin", "stats", "tasks",
            "trade", "faucet", "payment", "bridge", "staking",
            "nft", "wallet", "invite", "leaderboard"
        ],
        help="Command to execute (default: run)"
    )
    
    parser.add_argument("--headless", type=lambda x: x.lower() == "true",
                        default=None, help="Run browser headless (default: true)")
    parser.add_argument("--private-key", help="Wallet private key")
    parser.add_argument("--mnemonic", help="Wallet mnemonic phrase")
    parser.add_argument("--proxy", help="Proxy URL (http://host:port)")
    parser.add_argument("--checkin-interval", type=int, help="Check-in interval in hours")
    parser.add_argument("--multi", action="store_true", help="Multi-account mode")
    parser.add_argument("--auto-all", action="store_true", help="Run ALL features at once")
    parser.add_argument("--save", action="store_true", help="Save generated wallet to .env")
    
    # Trade options
    parser.add_argument("--from-token", help="Trade from token (default: BG)")
    parser.add_argument("--to-token", help="Trade to token (default: ETH)")
    parser.add_argument("--amount", help="Transaction amount")
    
    # Faucet / Bridge / Payment / Staking options
    parser.add_argument("--token", help="Token symbol")
    parser.add_argument("--recipient", help="Payment recipient address")
    parser.add_argument("--target-chain", help="Bridge target chain")
    parser.add_argument("--action", choices=["stake", "unstake"], help="Staking action")
    
    return parser.parse_args()


async def main():
    """Main entry point."""
    args = parse_args()
    
    # Load configuration
    config = load_config()
    
    # Override with CLI arguments
    if args.headless is not None:
        config.headless = args.headless
    if args.private_key:
        config.private_key = args.private_key
    if args.mnemonic:
        config.mnemonic = args.mnemonic
    if args.proxy:
        config.proxy = args.proxy
    if args.checkin_interval:
        config.checkin_interval_hours = args.checkin_interval
    
    # Setup file logging if configured
    if config.log_file:
        logger.add(
            config.log_file,
            rotation="10 MB",
            retention="7 days",
            level=config.log_level
        )
    
    utils.banner(
        [
            "Bullink Campaign Bot v1.0",
            "",
            f"Command:           {args.command}",
            f"Headless:          {config.headless}",
            f"Check-in interval: {config.checkin_interval_hours}h",
            f"Wallet configured: {config.wallet_configured}",
        ]
    )
    
    # Wallet command doesn't need browser
    if args.command == "wallet":
        await cmd_wallet(args)
        return
    
    # Create bot instance
    bot = BullinkBot(config)
    
    # Route commands
    commands = {
        "run": cmd_run,
        "auto": cmd_auto,
        "once": cmd_once,
        "checkin": cmd_checkin,
        "stats": cmd_stats,
        "tasks": cmd_tasks,
        "trade": cmd_trade,
        "faucet": cmd_faucet,
        "payment": cmd_payment,
        "bridge": cmd_bridge,
        "staking": cmd_staking,
        "nft": cmd_nft,
        "invite": cmd_invite,
        "leaderboard": cmd_leaderboard,
    }
    
    cmd_func = commands.get(args.command, cmd_run)
    
    try:
        await cmd_func(args, bot)
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        await bot.stop()
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        await bot.emergency_stop()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())

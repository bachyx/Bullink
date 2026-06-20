# Bullink Campaign Bot

Bot otomatisasi untuk [BullOne Campaign Season 1](https://www.bullone.ai/campaign). Bot ini menangani daily check-in, task claiming, NFT mint, dan monitoring statistik campaign secara otomatis.

## Fitur

- **Daily Check-in**: Otomatis check-in harian untuk mendapatkan Bullink Points (BP)
- **Task Automation**: Klaim otomatis task yang tersedia (daily & one-time)
- **NFT Mint**: Mint campaign testnet NFT (+300 BP)
- **Stats Monitoring**: Pantau BP, streak, rank, dan referrals secara real-time
- **Referral Link**: Generate dan salin invite link untuk referral program
- **Multi-account**: Dukungan untuk multiple wallet dalam satu bot
- **Leaderboard**: Lihat leaderboard terkini langsung dari terminal
- **Headless Mode**: Jalankan di background (default) atau dengan browser terlihat
- **Session Persistence**: Simpan sesi browser untuk login yang lebih cepat

## Arsitektur

```
bullink/
├── main.py              # Entry point & CLI handler
├── bot.py               # Core automation logic
├── api.py               # REST API client untuk BullOne endpoints
├── wallet.py            # Wallet provider & Ethereum provider injection
├── config.py            # Configuration management
├── requirements.txt     # Python dependencies
├── .env.example         # Example environment variables
└── README.md            # This file
```

## Instalasi

### 1. Clone/Download

```bash
cd bullink
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Konfigurasi

```bash
cp .env.example .env
# Edit .env dengan text editor favoritmu
```

**Konfigurasi minimal yang dibutuhkan:**

```env
PRIVATE_KEY=your_private_key_here_without_0x
HEADLESS=true
```

### 4. Jalankan Bot

```bash
# Mode default: scheduled loop
python main.py

# Run satu kali saja
python main.py once

# Cek stats saja (tanpa browser)
python main.py stats

# Generate wallet baru
python main.py wallet --save
```

## Penggunaan

### Commands

| Command | Deskripsi |
|---------|-----------|
| `run` | Loop otomatis (default) |
| `once` | Jalankan satu cycle lalu exit |
| `checkin` | Check-in harian saja |
| `stats` | Tampilkan statistik campaign |
| `tasks` | List task yang tersedia |
| `nft` | Mint NFT campaign |
| `wallet` | Generate wallet baru |
| `invite` | Tampilkan referral invite link |
| `leaderboard` | Tampilkan leaderboard top 10 |

### Options

| Option | Deskripsi |
|--------|-----------|
| `--headless true/false` | Mode headless browser |
| `--private-key KEY` | Private key via CLI |
| `--mnemonic PHRASE` | Mnemonic via CLI |
| `--proxy URL` | Proxy (http://host:port) |
| `--checkin-interval HOURS` | Interval antar cycle |
| `--multi` | Multi-account mode |
| `--save` | Simpan wallet ke .env |

### Contoh Penggunaan

```bash
# Run dengan browser terlihat
python main.py --headless=false once

# Check-in pakai wallet tertentu
python main.py --private-key=0xabc123 checkin

# Multi-account mode
python main.py --multi run

# Mode multi-account dengan multiple wallets
# Set di .env:
# ACCOUNTS_JSON=[{"private_key":"key1"},{"private_key":"key2"}]
python main.py --multi run
```

## Campaign Tasks (Otomatis)

Bot mendukung otomatisasi untuk task-task berikut:

### Daily Tasks
- Daily check-in (+20 BP base)
- Daily trade (setelah verifikator aktif)
- Standard/batch transfer
- Pay payment

### One-time Tasks
- Bind Twitter
- Follow Twitter
- Bind Discord
- Join Discord Server
- Claim faucet (BG, ETH, tUSDT)
- Bridge tokens
- Staking/Unstaking
- Create Payee account
- Retweet launch post

### Milestone Rewards
| Streak | Bonus BP |
|--------|----------|
| 7 hari | +100 |
| 14 hari | +300 |
| 30 hari | +800 |
| 60 hari | +3000 |
| 90 hari | +5000 |

### Referral System
- L1 (referral langsung): +20% BP mereka
- L2 (referral orang yang kamu refer): +10% BP mereka

## Keamanan

### Private Key

- **JANGAN PERNAH** share private key atau mnemonic publicly
- Simpan di `.env` file dan jangan commit ke GitHub
- Bot tidak mengirimkan private key ke server mana pun
- Private key hanya digunakan lokal untuk signing transaksi

```bash
# Tambahkan ke .gitignore
echo ".env" >> .gitignore
echo "*.log" >> .gitignore
echo "browser_data/" >> .gitignore
```

### Wallet Provider Injection

Bot menggunakan injected wallet provider yang mensimulasikan MetaMask/RainbowKit langsung di browser. Cara ini aman karena:

1. Private key **tidak** dikirim ke situs web
2. Signing terjadi secara lokal di bot
3. Hanya address dan signature yang dikirim ke server

## Troubleshooting

### Browser tidak muncul
```bash
# Disable headless mode untuk debugging
python main.py --headless=false once
```

### Playwright not found
```bash
# Install Playwright browsers
playwright install chromium

# Jika masih error
cd bullink
pip install --upgrade playwright
playwright install chromium
```

### Wallet tidak terkoneksi
- Pastikan `PRIVATE_KEY` atau `MNEMONIC` sudah diset di `.env`
- Jika restart, clear browser_data/ untuk sesi baru

### API calls gagal
- Check koneksi internet/proxy
- Website mungkin rate-limit traffic
- Tunggu beberapa menit lalu retry

### Check-in gagal
- Pastikan wallet sudah bound ke Twitter
- Pastikan wallet sudah server-authenticated
- Check campaign S1 masih aktif
- Sudah check-in hari ini? (UTC day deduplication)

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| playwright | >=1.40.0 | Browser automation |
| pydantic | >=2.0.0 | Data validation |
| python-dotenv | >=1.0.0 | Env var management |
| httpx | >=0.25.0 | HTTP client |
| loguru | >=0.7.0 | Logging |
| cryptography | >=41.0.0 | Encryption |
| web3 | >=6.0.0 | Ethereum interactions |
| eth-account | >=0.10.0 | Wallet management |

## Disclaimer

> **PERINGATAN**: Bot ini dibuat untuk tujuan edukasi dan otomatisasi personal. Penggunaan bot melanggar Terms of Service beberapa platform. Gunakan dengan risiko sendiri. Developer tidak bertanggung jawab atas suspension account, banned, atau kehilangan dana. Jangan menggunakan bot ini pada mainnet dengan dana riil. Campaign ini adalah testnet campaign.

## Lisensi

MIT License - Gunakan, modifikasi, dan distribusi secara bebas dengan menyertakan attribution.

---

**Built for BullOne Campaign Season 1**

Website: https://www.bullone.ai/campaign
Twitter: https://x.com/BullinkX
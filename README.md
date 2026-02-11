# Signal Forwarder Pro 🚀

An advanced Telegram bot designed to parse, format, and forward trading signals across multiple channels with real-time translation and media preservation.

## Key Features

- 📊 **Intelligent Signal Parsing**: Supports multiple signal formats (LONG, SHORT, Buy/Sell) with automatic detection of entry, targets, stop-loss, and leverage.
- 🌍 **Multi-Channel Support**: Forwards messages to a main target channel and a secondary English channel.
- ⚡ **Auto-Translation**: Automatically translates non-signal messages and Persian notes/warnings into English for the foreign channel.
- 🖼 **Media Preservation**: Preserves original photos and videos associated with signals or news when forwarding.
- 📝 **Mixed Content Support**: Captures additional Persian notes within signal messages and appends them as translated notes.
- 🛠 **Customizable Templates**: Uses different templates for different channels (e.g., removing exchange footers for the English audience).
- 🐳 **Dockerized Implementation**: Easy deployment using Docker and Docker Compose with PostgreSQL support.

## Project Structure

- `signal_forwarder.py`: The core bot logic and message processing.
- `parser_logic.py`: Extracted parsing engine for various signal formats.
- `config.py`: Configuration management via environment variables.
- `docker-compose.yml`: Infrastructure definition (Bot + PostgreSQL).

## Installation & Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/Salarlotfi5162/signal-forwarder-pro.git
   cd signal-forwarder-pro
   ```

2. **Configure Environment**:
   Create a `.env` file based on the following template:
   ```env
   API_ID=your_api_id
   API_HASH=your_api_hash
   SESSION_STRING=your_pyrogram_session
   SOURCE_CHANNEL_ID=-100...
   TARGET_CHANNEL_ID=-100...
   ENGLISH_CHANNEL_ID=-100...
   POLL_INTERVAL=10
   DB_USER=postgres
   DB_PASS=postgres_password
   DB_NAME=signal_forwarder_db
   ```

3. **Deploy with Docker**:
   ```bash
   docker compose up --build -d
   ```

## Technologies Used

- [Pyrogram](https://github.com/pyrogram/pyrogram) (Framework for Telegram API)
- [Deep-Translator](https://github.com/nidhaloff/deep-translator) (Translation engine)
- [PostgreSQL](https://www.postgresql.org/) (Database)
- [Docker](https://www.docker.com/) (Containerization)

## License

MIT License

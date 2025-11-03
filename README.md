# CLO Companion

AI-powered companion for CLO3D garment design software. Natural language interface for creating, editing, and iterating on virtual garments.

## Overview

CLO Companion bridges the gap between natural language design intent and CLO3D's technical interface, enabling:
- **Natural Language Design**: Describe garments in plain English
- **Automated Pattern Generation**: Generate CLO-compatible pattern files
- **Design Iteration**: Track design history with undo/redo
- **Render Management**: Configure and manage garment renders
- **Smart Feedback**: Interpret CLO's output and suggest improvements

## Project Structure

```
CLO-Companion/
├── api/                    # FastAPI backend
│   └── routes/             # API routes for garments and CLO integration
├── core/                   # Core business logic
│   ├── garments/           # Garment specs and processing
│   ├── garment_generator.py
│   ├── render_engine.py
│   └── llm_connector.py    # LLM interface
├── modules/
│   └── clo_companion/      # Main CLO integration module
├── web/                    # Web UI (React)
│   └── src/pages/          # Workshop interface
├── tests/                  # Unit and integration tests
├── scripts/                # Utility scripts
├── config/                 # Configuration files
└── docs/                   # Documentation
```

## Features

### Design Commands
- Create garments from natural language descriptions
- Modify existing patterns
- Apply fabric and color specifications
- Generate technical specifications

### CLO3D Integration Modes

#### Mode A: Socket Bridge (Recommended)
- Real-time bidirectional communication
- Runs CLO bridge listener inside CLO's Python environment
- Immediate feedback and error handling

#### Mode B: File-Based Communication
- Script generation for manual execution
- User reviews and runs scripts in CLO
- Works in air-gapped environments

### Design Management
- Design state tracking
- Undo/redo functionality
- Design history and versioning
- Export to various formats

## Quick Start

### Prerequisites
- Python 3.9+
- CLO3D software installed
- Ollama with Llama 3.2 model

### Installation

```bash
# Clone repository
git clone https://github.com/[username]/CLO-Companion.git
cd CLO-Companion

# Install dependencies
pip install -r requirements.txt

# Configure CLO integration
cp config/clo_companion_config.json.example config/clo_companion_config.json
# Edit config with your CLO installation path
```

### Running CLO Companion

#### Option 1: Socket Bridge Mode
```bash
# 1. Start CLO3D
# 2. In CLO's Python console, run:
#    exec(open('path/to/clo_bridge_listener.py').read())
# 3. Start the companion API
python api/clo_api.py
```

#### Option 2: Script Generation Mode
```bash
# Start the companion API
python api/clo_api.py

# Use the web UI to generate scripts
# Scripts are saved to exports/clo_scripts/
# Manually run them in CLO3D
```

## Usage

### Web Interface
Access the Workshop UI at `http://localhost:5001` (default) to:
- Design garments using natural language
- View generated patterns and specifications
- Manage design history
- Configure render settings

### API Endpoints
- `POST /api/garments/generate` - Generate new garment
- `GET /api/garments/list` - List all garments
- `POST /api/clo/execute` - Execute CLO command
- `GET /api/clo/status` - Check CLO connection status

## Documentation

- `docs/CLO_COMPANION_SPEC.md` - Technical specification
- `docs/CLO_COMPANION_USER_GUIDE.md` - User guide
- `docs/CLO_ITERATION_GUIDE.md` - Design iteration workflows
- `docs/CLO_PROMPT_ROUTER_GUIDE.md` - Prompt routing system
- `docs/CLO_AUTOROUTER_GUIDE.md` - Automatic routing

## Technology Stack

- **Backend**: FastAPI (Python)
- **Frontend**: React + Vite
- **LLM**: Ollama (Llama 3.2)
- **CLO Integration**: Python scripting API
- **Communication**: TCP sockets or file-based

## Separation from RAGGITY ZYZTEM

This project was originally part of the RAGGITY ZYZTEM academic RAG system but has been separated into its own repository for focused development. The two projects share some utility code (LLM connectors, logging) but are otherwise independent.

**Related Project**: [RAGGITY ZYZTEM](https://github.com/[username]/RAG_System) - Academic RAG and research paper management

## Development Status

**Status**: Active Development  
**Version**: 1.0.0  
**Last Updated**: November 3, 2025

## License

MIT License

## Author

Julian Poopat

## Contributing

This is a personal project. For questions or collaboration, please open an issue.

---

**Note**: This project requires CLO3D software (commercial license required separately).


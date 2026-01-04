# Json2RPGDesu 🎮✨

A kawaii text-based RPG engine written in Python that lets you create and play interactive stories with multiple paths, combat encounters, and group decision-making mechanics.

![Python Version](https://img.shields.io/badge/python-3.6+-blue.svg)
![Test Status](https://img.shields.io/badge/tests-68%20passing-brightgreen.svg)

## ✨ Features

- 🎭 **Interactive Storytelling**: Create branching narratives with multiple paths and endings
- ⚔️ **Turn-Based Combat**: Engage in strategic battles with customizable enemies
- 🤝 **Multiplayer Support**: Play with friends in a shared story experience
- 🗳️ **Voting System**: Make group decisions that affect the story
- 🎨 **Colorful UI**: Enjoy a kawaii-themed terminal interface with pastel colors
- 💝 **Status Effects**: Implement buffs, healing, and other effects
- 📝 **Story Editor**: Create and edit stories using JSON format
- 🔍 **Story Visualizer**: Interactive graph visualization of story paths and connections
- ✏️ **Visual Story Editor**: User-friendly interface for creating and editing stories
- 🧪 **TDD-Based Development**: 100% test coverage with comprehensive test suite
- 🐛 **Bug-Free Engine**: All edge cases handled, zero division protected, proper validation

## 🚀 Documentation

- [Story Writing Guide](Story_Guidelines.md) - Best practices and formatting rules
- [Technical Documentation](technical_docs.md) - Detailed system architecture
- [Progress Report](docs/PROGRESS.md) - Development progress and roadmap
- [Bug Fixes](docs/TEST_FIXES.md) - Test-driven bug fixes and improvements

## 🚀 Quick Start

### 1. Clone and Setup
```bash
git clone https://github.com/PoorDoomer/Json2RPGDesu.git
cd Json2RPGDesu
pip install -r requirements.txt
```

### 2. Run Tests (Optional but Recommended)
```bash
pytest tests/ -v
```

### 3. Play the Game
```bash
python main.py
```

## 📋 Requirements

- Python 3.6+
- colorama
- pytest >= 7.4.0 (for development/testing)

## 🎮 How to Play

1. Launch `main.py`
2. Enter player names (supports 4 players currently)
3. Navigate through the story by making choices
4. Engage in combat and make group decisions
5. Enjoy multiple endings based on your choices!

## 🧪 Testing

The project uses TDD with 100% test coverage:

```bash
# Run all tests
pytest tests/ -v

# Run specific test suites
pytest tests/test_player.py -v  # Player class tests (34 tests)
pytest tests/test_game.py -v     # Game engine tests (34 tests)

# Run with coverage
pytest tests/ --cov=. --cov-report=html
```

**Test Results:** 68/68 tests passing (100%)

### Test Coverage
- ✅ Player initialization and stats
- ✅ Dice rolling mechanics
- ✅ Damage calculation
- ✅ Healing mechanics (with edge case protection)
- ✅ Status effects
- ✅ Game initialization
- ✅ Story loading and validation
- ✅ Progress tracking
- ✅ Placeholder replacement
- ✅ State management
- ✅ Color configuration

## 📝 Creating Stories

Stories are written in JSON format. See [Story Guidelines](Story_Guidelines.md) for detailed instructions.

Basic structure:
```json
{
  "config": {
    "colors": {
      "dialogue": "cyan",
      "combat": "red"
    }
  },
  "start": {
    "description": {
      "text": "Your adventure begins here!",
      "color": "cyan"
    },
    "choices": [
      {
        "text": "Begin your journey",
        "next_scene": "first_choice"
      }
    ]
  }
}
```

## 🎯 Features in Detail

### Combat System
- Turn-based battles
- Strategic choices (Attack, Defend, Heal, Special)
- Status effects and buffs
- Health bar visualization

### Multiplayer Features
- Multiple player support (currently 4)
- Turn rotation system
- Group voting mechanics
- Shared adventure experience

### Recent Improvements (Bug Fixes via TDD)
1. ✅ Dead players cannot be healed anymore (security fix)
2. ✅ Negative healing values are ignored (logic fix)
3. ✅ Division by zero protected in progress tracking (crash fix)
4. ✅ All edge cases properly tested and handled

See [docs/TEST_FIXES.md](docs/TEST_FIXES.md) for detailed information.

## 🛠️ Development

### Project Structure
```
Json2RPGDesu/
├── game_engine.py      # Main game engine
├── main.py             # Entry point
├── story.json          # Sample story
├── requirements.txt    # Dependencies
├── README.md          # This file
├── visualizer.html    # Story visualizer
├── script.js          # Visualizer JavaScript
├── Story_Guidelines.md    # Story writing guide
├── technical_docs.md  # Technical documentation
├── .gitignore        # Git ignore rules
├── tests/            # Test suite
│   ├── conftest.py  # Test configuration
│   ├── test_player.py   # Player tests
│   └── test_game.py     # Game engine tests
└── docs/             # Documentation
    ├── PROGRESS.md      # Development progress
    └── TEST_FIXES.md    # Bug fixes documentation
```

### Running Tests
```bash
# Run all tests with verbose output
pytest tests/ -v

# Run with detailed failure info
pytest tests/ --tb=short

# Run specific test class
pytest tests/test_player.py::TestPlayerInitialization -v

# Generate coverage report
pytest tests/ --cov=. --cov-report=html
```

## 🏆 Milestones Completed

✅ **Phase 1: Foundation & Testing (100% Complete)**
- TDD infrastructure setup
- 68 comprehensive tests (100% passing)
- Bug fixes via TDD (dead player healing, negative heal, division by zero)
- Mock configuration for clean test runs

⚠️ **Phase 2: Settings & Configuration (In Progress)**
- Settings system framework
- Configurable player count
- Single player mode
- Game configuration

❌ **Phase 3: Inventory System (Pending)**
- Item class design
- Inventory management
- Equipment slots

❌ **Phase 4: Enhanced Combat (Pending)**
- AI improvements
- New combat actions
- Enemy variety

## 🙏 Acknowledgments

- Inspired by classic text-based RPGs
- Built with love for the anime and kawaii community
- TDD methodology for quality assurance
- Special thanks to all contributors!

## 📞 Contact

- GitHub: [@PoorDoomer](https://github.com/PoorDoomer)
- Twitter: [@Khayef1](https://twitter.com/Khayef1)

---

Made with ❤️ and lots of ✨ magic ✨ and 🧪 tests!

## 🛠️ Story Creation Tools

### Story Visualizer
Open `visualizer.html` to access the story visualizer:
- Interactive graph visualization
- Node-based scene representation
- Color-coded paths for different choice types
- Search and filter functionality
- Validation checking for broken links
-Zoom and pan controls
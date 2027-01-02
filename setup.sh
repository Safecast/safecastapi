#!/bin/bash
"""
Setup script for Safecast API - Modern Edition
"""

echo "Setting up Safecast API - Modern Edition..."

# Check if Python 3.8+ is installed
python_version=$(python3 --version 2>&1 | awk '{print $2}' | cut -d. -f1,2)
required_version="3.8"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "Error: Python 3.8 or higher is required. Found: $python_version"
    exit 1
fi

echo "Python version: $python_version ✓"

# Create virtual environment
echo "Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Create necessary directories
echo "Creating necessary directories..."
mkdir -p uploads
mkdir -p logs

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating .env file..."
    cat > .env << EOF
# Safecast API Configuration
SECRET_KEY=your-secret-key-change-in-production
DEBUG=true
LOG_LEVEL=INFO
DATABASE_PATH=./safecast.db
UPLOAD_DIR=./uploads
EOF
    echo "Created .env file. Please update SECRET_KEY for production use."
fi

echo ""
echo "Setup complete! 🎉"
echo ""
echo "To start the API:"
echo "  source venv/bin/activate"
echo "  python run.py"
echo ""
echo "The API will be available at: http://localhost:8000"
echo "Interactive docs at: http://localhost:8000/docs"
echo ""
echo "Remember to:"
echo "  1. Update the SECRET_KEY in .env for production"
echo "  2. Configure your database settings if needed"
echo "  3. Set up proper logging configuration"

#!/usr/bin/env bash

echo Removing current venv
deactivate 2>/dev/null || true
rm -rf .venv          # or venv / whatever your directory is named
echo
echo Creating new venv
python3 -m venv .venv
source .venv/bin/activate
echo 
echo Upgrading pip
python -m pip install --upgrade pip
echo 
echo Installing requirements
python -m pip install -r requirements.txt
echo 
echo Security audit of dependencies
pip-audit

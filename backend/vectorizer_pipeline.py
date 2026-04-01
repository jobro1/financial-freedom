import subprocess
import time
import sys
import os
from datetime import datetime

# --- CONFIGURATION: SET YOUR PATHS HERE ---
# Adjust these folder names to match your actual directory structure
SCRAPER_DIR = os.path.join("backend", "scrapers")
VECTORIZER_DIR = os.path.join("backend", "vectorizer")

def run_script(folder, script_name):
    """Navigates to the folder and runs the script."""
    script_path = os.path.join(folder, script_name)
    
    print(f"\n{'='*60}")
    print(f"🚀 STARTING: {script_name}")
    print(f"📍 Location: {os.path.abspath(script_path)}")
    print(f"⏰ Time: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*60}")
    
    if not os.path.exists(script_path):
        print(f"❌ ERROR: File not found at {script_path}")
        return False

    try:
        # Run the script using the current Python executable
        result = subprocess.run([sys.executable, script_path], check=True)
        print(f"✅ FINISHED: {script_name}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ ERROR: {script_name} failed (Exit Code: {e.returncode})")
        return False

def main():
    start_all = datetime.now()
    print(f"🏁 Financial Freedom Pipeline Initiated")

    # 1. Run Price Scraper
    price_success = run_script(SCRAPER_DIR, "koerslijstscraper.py")

    # 2. Run News Scraper
    news_success = run_script(SCRAPER_DIR, "nieuws_scraper.py")

    # 3. Wait for Azure consistency
    if price_success or news_success:
        print("\n⏳ Waiting 5 seconds for Azure Blob Service to sync...")
        time.sleep(5)

        # 4. Run Vectorizer
        run_script(VECTORIZER_DIR, "vectorization.py")
    else:
        print("\n⚠️ Pipeline Halted: Scrapers failed to upload data.")

    end_all = datetime.now()
    print(f"\n{'='*60}")
    print(f"🏆 PIPELINE COMPLETE | Total Time: {end_all - start_all}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
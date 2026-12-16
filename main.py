#!/usr/bin/env python3
import sys
from mayg.core import Config, MAYGBot, load_dotenv

def main():
    load_dotenv()
    bot=MAYGBot(Config.from_env())
    try: bot.run()
    except KeyboardInterrupt: print("MAYG imesimamishwa.")
    except Exception as exc:
        print(f"Imeshindwa kuanzisha MAYG: {exc}",file=sys.stderr); return 1
    finally: bot.store.close()
    return 0

if __name__=="__main__": raise SystemExit(main())

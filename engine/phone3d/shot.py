import base64, json, sys
from playwright.sync_api import sync_playwright
fin = sys.argv[1] if len(sys.argv) > 1 else "black"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/opt/pw-browsers/chromium", args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 800, "height": 800})
    pg.on("console", lambda m: print("console:", m.text))
    pg.goto(f"http://localhost:8765/index.html?k=4&finish={fin}")
    pg.wait_for_function("window.__done === true", timeout=120000)
    o = pg.evaluate("window.__out")
    open(f"/tmp/phone3d/phone-{fin}.png", "wb").write(base64.b64decode(o["png"].split(",")[1]))
    o.pop("png"); print(json.dumps(o))
    b.close()

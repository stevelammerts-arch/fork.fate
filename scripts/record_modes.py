"""Record footage for the 'Where to first?' explainer (540x960 -> 9:16).

Segments -> /app/scripts/modes_rec/<name>/*.webm
  0_chooser: realm sealed -> mode chooser held, arrow visits each of the 4 tables
  1_solo:    Solo -> guided 4 steps -> seal -> shuffle -> reveal
  2_group / 3_crawls / 4_passports: pick the table -> flip through its 4-page guide
"""
import asyncio
import os
import shutil
from playwright.async_api import async_playwright
from record_promo import point_at

URL = "https://web-fate-launch.preview.emergentagent.com"
OUT = "/app/scripts/modes_rec"
BASE = """
localStorage.setItem('ff_guide_seen','1');
localStorage.setItem('ff_theme_chosen','1');
localStorage.setItem('ff_theme_hint_seen','1');
localStorage.setItem('ff_scenery_tip','1');
localStorage.setItem('ff_backup_nudged','1');
localStorage.setItem('ff_inbox','[]');
localStorage.setItem('ff_install_help_snooze', String(Date.now() + 9e9));
localStorage.setItem('ff_points_day', new Date().toISOString().slice(0,10));
localStorage.setItem('ff_season_announced', 'x');
localStorage.setItem('ff_recap_prompted', new Date().toISOString().slice(0,7));
"""
HIDE_BELL = "[data-testid=inbox-bell]{display:none !important}"


async def ctx_for(browser, name, theme):
    ctx = await browser.new_context(viewport={"width": 540, "height": 960}, record_video_dir=f"{OUT}/{name}", record_video_size={"width": 540, "height": 960})
    await ctx.add_init_script(BASE + f"localStorage.setItem('ff_theme','{theme}');localStorage.setItem('ff_season_announced','wishbone-'+new Date().getFullYear());")
    page = await ctx.new_page()
    await page.goto(URL, wait_until="domcontentloaded")
    await page.add_style_tag(content=HIDE_BELL)
    await page.wait_for_selector(f'[data-testid="theme-welcome-option-{theme}"]', timeout=15000)
    await page.wait_for_timeout(600)
    await page.click(f'[data-testid="theme-welcome-option-{theme}"]', force=True)
    await page.wait_for_selector('[data-testid="mode-chooser"]', timeout=8000)
    return ctx, page


async def seg_chooser(browser):
    ctx, page = await ctx_for(browser, "0_chooser", "dark")
    await page.wait_for_timeout(2600)
    for m in ["solo", "group", "crawls", "passports"]:
        await point_at(page, f'[data-testid="mode-chooser-{m}"]', 1500)
    await page.wait_for_timeout(800)
    await ctx.close()


async def seg_solo(browser):
    ctx, page = await ctx_for(browser, "1_solo", "dark")
    await page.wait_for_timeout(500)
    await point_at(page, '[data-testid="mode-chooser-solo"]', 900)
    await page.click('[data-testid="mode-chooser-solo"]', force=True)
    await page.wait_for_timeout(1200)
    await point_at(page, '[data-testid="guided-interest-food"]', 900)
    await page.click('[data-testid="guided-interest-food"]', force=True)
    await page.wait_for_timeout(500)
    await page.fill('[data-testid="guided-zip-input"]', "90210")
    await point_at(page, '[data-testid="guided-location-next"]', 800)
    await page.click('[data-testid="guided-location-next"]', force=True)
    await page.wait_for_timeout(700)
    await point_at(page, '[data-testid="guided-surprise-me"]', 800)
    await page.click('[data-testid="guided-surprise-me"]', force=True)
    await page.wait_for_timeout(700)
    await point_at(page, '[data-testid="guided-seal-button"]', 900)
    await page.click('[data-testid="guided-seal-button"]', force=True)
    await page.wait_for_timeout(16000)
    await ctx.close()


async def seg_guide(browser, name, theme, mode):
    ctx, page = await ctx_for(browser, name, theme)
    await page.wait_for_timeout(500)
    await point_at(page, f'[data-testid="mode-chooser-{mode}"]', 900)
    await page.click(f'[data-testid="mode-chooser-{mode}"]', force=True)
    await page.wait_for_selector('[data-testid="mode-guide"]', timeout=8000)
    await page.wait_for_timeout(2300)
    for _ in range(3):
        await page.click('[data-testid="mode-guide-next"]', force=True)
        await page.wait_for_timeout(2500)
    await page.wait_for_timeout(800)
    await ctx.close()


async def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        await seg_chooser(browser)
        await seg_solo(browser)
        await seg_guide(browser, "2_group", "light", "group")
        await seg_guide(browser, "3_crawls", "cyber", "crawls")
        await seg_guide(browser, "4_passports", "fantasy", "passports")
        await browser.close()
    for root, _, files in os.walk(OUT):
        for f in files:
            print(os.path.join(root, f))


asyncio.run(main())

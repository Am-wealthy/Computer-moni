import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        # Launch in headless mode so it doesn't try to open a window on your phone screen
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        
        print("Starting bot...")
        
        # 1. Go to Gemini
        await page.goto("https://gemini.google.com")
        
        # Wait for the chat input box to appear
        # Note: Selectors can change. If this fails, inspect the element and update the selector.
        await page.wait_for_selector('textarea', timeout=10000)
        
        # 2. Type your prompt
        prompt = "A cinematic shot of a church organist playing, warm lighting, 4k"
        await page.fill('textarea', prompt)
        
        # 3. Click the send button
        # You might need to adjust this selector based on the actual button class
        await page.click('button[type="submit"]')
        
        # 4. Wait for the image to generate
        # This waits for an image tag to appear in the response area
        await page.wait_for_selector('img', timeout=60000)
        
        # 5. Save the image
        # Get the URL of the generated image
        img_url = await page.locator('img').first.get_attribute('src')
        
        # Download it
        async with p.chromium.connect_over_cdp(f"https://chromium-browser-screenshot") as connected_browser:
             # Simple fallback: just screenshot the page if downloading by URL is tricky on mobile
            await page.screenshot(path="output.png")
            
        print("Done! Check your files.")
        await browser.close()

asyncio.run(main())

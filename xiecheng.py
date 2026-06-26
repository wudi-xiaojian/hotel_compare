from playwright.sync_api import sync_playwright
import time
import sys
import urllib.parse
import os
import re


def modify_ctrip_url_dates(current_url, checkin, checkout):
    target_in = checkin.replace('-', '/')
    target_out = checkout.replace('-', '/')
    parsed_url = urllib.parse.urlparse(current_url)
    query_params = urllib.parse.parse_qs(parsed_url.query)
    query_params['checkin'] = [target_in]
    query_params['checkout'] = [target_out]
    new_query = urllib.parse.urlencode(query_params, doseq=True)
    return urllib.parse.urlunparse(parsed_url._replace(query=new_query))


def build_clean_detail_url(hotel_id, checkin, checkout):
    """
    🎯 核心算法：剔除用户级别的冗余追踪参数，拼接成最纯净、高响应率的详情页官方链接
    """
    # 格式化日期确保为 YYYY-MM-DD
    clean_in = checkin.replace('/', '-')
    clean_out = checkout.replace('/', '-')

    # 组装纯净版标准详情页模板
    base_template = "https://hotels.ctrip.com/hotels/detail/?"
    params = {
        "hotelId": hotel_id,
        "checkIn": clean_in,
        "checkOut": clean_out,
        "adult": "2",  # 默认标配2成人
        "children": "0",  # 默认0儿童
        "crn": "1",
        "curr": "CNY"
    }
    return base_template + urllib.parse.urlencode(params)


def scrape_ctrip_with_urls(city, hotel_name, checkin_date, checkout_date):
    user_data_dir = os.path.abspath("./ctrip_user_data")
    print(f"🚀 启动【详情页网址自动拼接版】全量脚本...")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,
            args=['--disable-blink-features=AutomationControlled'],
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={'width': 1400, 'height': 900}
        )

        page = context.pages[0] if context.pages else context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        modifier = "Meta" if sys.platform == "darwin" else "Control"

        try:
            # 1. 打开主页
            page.goto("https://hotels.ctrip.com/", timeout=60000, wait_until="domcontentloaded")
            time.sleep(2)

            # ================= STEP 1: 输入城市 =================
            city_input = page.locator('input[placeholder*="城市"], input[placeholder*="目的地"]').first
            city_input.wait_for(state="visible", timeout=10000)
            city_input.click()
            city_input.fill("")
            city_input.type(city, delay=150)
            time.sleep(2)

            selectors = ['.pop-box li', '.search-suggest-item', f'xpath=//li[contains(., "{city}")]']
            clicked = False
            for selector in selectors:
                try:
                    item = page.locator(selector).first
                    if item.is_visible(timeout=300):
                        item.click()
                        clicked = True
                        break
                except:
                    continue

            if not clicked: time.sleep(3)
            page.keyboard.press("Escape")
            time.sleep(0.5)

            # ================= STEP 2: 输入酒店 =================
            keyword_selectors = ['input[placeholder*="关键字"]', 'input[placeholder*="地标"]',
                                 'input[placeholder*="商圈"]']
            keyword_input = None
            for selector in keyword_selectors:
                try:
                    el = page.locator(selector).first
                    if el.is_visible(timeout=300):
                        keyword_input = el
                        break
                except:
                    continue
            if keyword_input is None: keyword_input = page.locator('input[type="text"]').last

            keyword_input.click()
            page.keyboard.press(f"{modifier}+A")
            page.keyboard.press("Backspace")
            keyword_input.type(hotel_name, delay=100)
            time.sleep(1)
            page.keyboard.press("Escape")
            time.sleep(0.5)

            # ================= STEP 3: 点击搜索 =================
            search_btn = page.locator('button:has-text("搜索"), .search-btn, .btn_search').first
            search_btn.click()

            page.wait_for_url("**/hotels/list**", timeout=20000, wait_until="domcontentloaded")
            current_url = page.url

            # ================= STEP 4: 篡改 URL 日期 =================
            final_url = modify_ctrip_url_dates(current_url, checkin_date, checkout_date)
            page.goto(final_url, timeout=60000, wait_until="domcontentloaded")
            print("🔄 正在读取当前搜索结果总店数...")
            time.sleep(5)

            # ================= STEP 5: 动态提取总店数 =================
            total_count = 999
            try:
                count_locator = page.locator('[class*="hotel-count-tip"], [aria-label*="找到"]').first
                count_locator.wait_for(state="visible", timeout=10000)
                raw_text = count_locator.inner_text() or count_locator.get_attribute("aria-label") or ""
                count_match = re.search(r'找到\s*(\d+)\s*家酒店', raw_text)
                if count_match:
                    total_count = int(count_match.group(1))
                    print(f"🎯 页面成功锁定！目标总数：共【{total_count}】家酒店。")
            except:
                print("⚠️ 未能提取到总店数，采用兜底滚屏模式。")

            # ================= STEP 6: 精准滚屏 + 序号 + 详情页 URL 动态拼装 =================
            print("\n======================= 📊 实时全量酒店账单 (含跳转超链接) =======================")

            all_scraped_hotels = {}
            no_new_data_scroll_count = 0
            max_scroll_attempts = 80

            for scroll_step in range(max_scroll_attempts):
                hotel_cards_selector = '[class*="hotel-card"], [class*="with-tag-item"], .list-item'
                hotel_cards = page.locator(hotel_cards_selector).all()

                new_data_found_this_turn = False

                for card in hotel_cards:
                    try:
                        # 1. 名字精准定位
                        name_el = card.locator('.hotelName').first
                        if not name_el.is_visible():
                            name_el = card.locator('[class*="hotel-name"]').first
                        if not name_el.is_visible(): continue
                        hotel_title = name_el.inner_text().replace('\n', ' ').strip()

                        # 2. 价格精准定位
                        price_el = card.locator('.sale').first
                        if not price_el.is_visible():
                            price_el = card.locator('[class*="price-num"], [class*="real-price"]').first
                        clean_price = "".join(
                            filter(str.isdigit, price_el.inner_text())) if price_el.is_visible() else "暂无"

                        # 3. 提取唯一ID
                        hotel_id = None
                        for attr in ["data-id", "data-hotelid", "id"]:
                            val = card.get_attribute(attr)
                            if val and val.isdigit():
                                hotel_id = val
                                break
                        if not hotel_id:
                            links = card.locator('a').all()
                            for link in links:
                                href = link.get_attribute("href") or ""
                                match = re.search(r'detail/(\d+)|hotels/(\d+)', href)
                                if match:
                                    hotel_id = match.group(1) or match.group(2)
                                    break

                        # 4. 去重并动态拼接详情页 URL
                        if hotel_id and hotel_id not in all_scraped_hotels:
                            # 🔥 调用拼接引擎
                            detail_url = build_clean_detail_url(hotel_id, checkin_date, checkout_date)

                            all_scraped_hotels[hotel_id] = {"name": hotel_title, "price": clean_price,
                                                            "url": detail_url}

                            serial_num = len(all_scraped_hotels)
                            # 在控制台优雅地输出所有维度数据
                            print(f"✨ [{serial_num}/{total_count}] 🏨 名称: {hotel_title}")
                            print(f"   🆔 ID: {hotel_id:<9} | 💰 价格: ¥{clean_price:<5}")
                            print(f"   🔗 详情页直达链接: {detail_url}")
                            print("-" * 75)

                            new_data_found_this_turn = True

                            if serial_num >= total_count:
                                print(f"\n🏁 【完美触发】已成功斩获全部 {total_count} 家酒店及对应的跳转网址，主动急停！")
                                break

                    except Exception:
                        continue

                if len(all_scraped_hotels) >= total_count:
                    break

                page.evaluate("window.scrollBy(0, 900)")
                time.sleep(1.8)

                if not new_data_found_this_turn:
                    no_new_data_scroll_count += 1
                    if no_new_data_scroll_count >= 6:
                        print("🏁 【通知】页面已滚不动，兜底策略强行切断。")
                        break
                else:
                    no_new_data_scroll_count = 0

            print(f"\n==================================================================\n")
            print(f"🎉 战果统计：本次成功收割了 {len(all_scraped_hotels)} 家酒店的完整名称、价格及直达 URL 矩阵！")
            print(f"==================================================================\n")
            time.sleep(5)

        except Exception as e:
            print(f"❌ 运行遭遇阻碍: {e}")
        finally:
            context.close()


if __name__ == "__main__":
    scrape_ctrip_with_urls(
        city="厦门",
        hotel_name="全季酒店",
        checkin_date="2026-06-25",
        checkout_date="2026-06-26"
    )
from playwright.sync_api import sync_playwright
import time
import sys
import urllib.parse
import os
import re
import random


def modify_fliggy_url_dates(current_url, checkin, checkout):
    """
    🧬 飞猪专用 URL 日期校准器（终极双重保险）
    """
    clean_in = checkin.replace('/', '-')
    clean_out = checkout.replace('/', '-')

    parsed_url = urllib.parse.urlparse(current_url)
    query_params = urllib.parse.parse_qs(parsed_url.query)

    query_params['checkIn'] = [clean_in]
    query_params['checkOut'] = [clean_out]

    new_query = urllib.parse.urlencode(query_params, doseq=True)
    return urllib.parse.urlunparse(parsed_url._replace(query=new_query))


def build_fliggy_detail_url(hotel_id, checkin, checkout):
    """
    🔗 飞猪清道夫：还原最纯净的官方详情页跳转链接
    """
    clean_in = checkin.replace('/', '-')
    clean_out = checkout.replace('/', '-')
    base_template = "https://hotel.fliggy.com/hotel_detail2.htm?"
    params = {
        "hotelId": hotel_id,
        "checkIn": clean_in,
        "checkOut": clean_out
    }
    return base_template + urllib.parse.urlencode(params)


def check_and_handle_slider(page):
    """
    🛡️ 阿里系终极滑块拦截与智能熔断防御系统
    """
    slider_selectors = [
        'text="请拖动下方滑块"',
        '#nc_1_wrapper',
        '.nc-container',
        '[id*="nocaptcha"]',
        'iframe[src*="nocaptcha"]',
        '#baxia-dialog-content',
        '[class*="sufei"]'
    ]

    is_blocked = False
    for selector in slider_selectors:
        try:
            if page.locator(selector).first.is_visible(timeout=100):
                is_blocked = True
                break
        except:
            continue

    if is_blocked:
        print("\n🚨🚨🚨 [风控拦截] 飞猪弹出了验证滑块！")
        print("⏰ 脚本已自动为你【暂停挂起】。请立刻移步到浏览器窗口，用鼠标【手动完成滑块拼接】！")
        print("⏰ 脚本会持续在后台侦听，一旦你手动划过去，它会瞬间自动复活继续爬取...")

        while True:
            time.sleep(1)
            still_blocked = False
            for selector in slider_selectors:
                try:
                    if page.locator(selector).first.is_visible(timeout=100):
                        still_blocked = True
                        break
                except:
                    continue

            if not still_blocked:
                print("✅ [解除警报] 检测到滑块已被消灭！风控解除，继续全自动作业...\n")
                time.sleep(1.5)
                break


def scrape_fliggy_complete_system(city, hotel_name, checkin_date, checkout_date):
    user_data_dir = os.path.abspath("./fliggy_user_data")
    print(f"🚀 启动【飞猪全量对齐 - JS底层无感注入日期版】脚本...")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-sandbox',
                '--disable-infobars'
            ],
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            viewport={'width': 1400, 'height': 900}
        )

        page = context.pages[0] if context.pages else context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        modifier = "Meta" if sys.platform == "darwin" else "Control"

        try:
            # 打开目的地主页
            target_homepage = "https://www.fliggy.com/?spm=181.11358650.menu.dhotel.3250223epyDO2x&tab=hotel"
            page.goto(target_homepage, timeout=60000, wait_until="domcontentloaded")
            time.sleep(3)

            # 【首次登录冷启动引导】
            if "登录" in page.content() or page.locator('text="请登录"').is_visible():
                print("\n========================================================")
                print("🚨 [重要提示] 检测到需要登录身份，请在浏览器里完成扫码登录。")
                print("⏰ 脚本将静止等待 45 秒，首次登录成功后未来即可免登...")
                print("========================================================\n")
                time.sleep(45)

            # ================= STEP 1: 精准对齐 data-testid 输入城市 =================
            print(f"🌆 正在定位城市节点: [data-testid=\"domestic-city-input\"]")
            city_input = page.locator('input[data-testid="domestic-city-input"]').first
            city_input.wait_for(state="visible", timeout=15000)
            city_input.click()
            city_input.fill("")
            city_input.type(city, delay=150)
            time.sleep(2)

            # 点击热门下拉选单匹配项
            target_city_popup = page.locator(f'[data-testid="popular-city-{city}"]').first
            if target_city_popup.is_visible(timeout=1000):
                target_city_popup.click()
            else:
                page.keyboard.press("Enter")

            time.sleep(1)
            page.keyboard.press("Escape")

            # ================= STEP 2: 精准对齐 data-testid 输入酒店关键字 =================
            print(f"🏨 正在定位关键字节点: [data-testid=\"domestic-keyword-input\"]")
            keyword_input = page.locator('input[data-testid="domestic-keyword-input"]').first
            keyword_input.click()
            page.keyboard.press(f"{modifier}+A")
            page.keyboard.press("Backspace")
            keyword_input.type(hotel_name, delay=120)
            time.sleep(1)
            page.keyboard.press("Escape")
            time.sleep(0.5)

            # ================= STEP 2.5: 【核心突破】无感 JS 注入日期，彻底告别页面滚动 =================
            print(f"📅 正在启动底层分子级 JS 注入系统...")
            print(f"   📥 注入入住: {checkin_date} | 📤 注入离店: {checkout_date}")

            page.evaluate('''([inDate, outDate]) => {
                // 专门对付 React 16+ 内部状态拦截的赋值器
                function setReactInputValue(element, value) {
                    const lastValue = element.value;
                    element.value = value;
                    const tracker = element._valueTracker;
                    if (tracker) {
                        tracker.setValue(lastValue);
                    }
                    // 广播事件，强行逼迫前端框架更新内部 State
                    element.dispatchEvent(new Event('input', {bubbles: true}));
                    element.dispatchEvent(new Event('change', {bubbles: true}));
                }

                const checkinInput = document.querySelector('input[data-testid="domestic-checkin-date-input"]');
                const checkoutInput = document.querySelector('input[data-testid="domestic-checkout-date-input"]');
                const pickerDiv = document.querySelector('[data-testid="domestic-date-picker"]');

                // 1. 强行渗透 React State 赋值
                if (checkinInput) setReactInputValue(checkinInput, inDate);
                if (checkoutInput) setReactInputValue(checkoutInput, outDate);

                // 2. 同步篡改外层包裹盒子的阿里埋点 data 属性，顺从它的表单校验
                if (pickerDiv) {
                    pickerDiv.setAttribute('data-agent-checkin', inDate);
                    pickerDiv.setAttribute('data-agent-checkout', outDate);
                }
            }''', [checkin_date, checkout_date])

            time.sleep(1)  # 留出 1 秒给前端框架反应时间

            # ================= STEP 3: 精准对齐 data-testid 点击搜索按钮 =================
            print(f"🚀 🎯 强力锁定搜索按钮: [data-testid=\"domestic-search-button\"]")
            search_btn = page.locator('[data-testid="domestic-search-button"]').first
            search_btn.wait_for(state="visible", timeout=5000)

            # 使用 force=True 强行点击，哪怕有残存的透明浮层挡着也能点中，且绝对不会触发自动滚动
            search_btn.click(force=True)

            # 稳健跨越到列表页
            page.wait_for_url(lambda url: "hotel" in url and ("list" in url.lower() or "search" in url.lower()),
                              timeout=25000)
            current_url = page.url

            # ================= STEP 4: 强行魔改 URL 日期（二次兜底核准） =================
            print("🧬 正在后台进行 URL 日期二次核对校准...")
            final_url = modify_fliggy_url_dates(current_url, checkin_date, checkout_date)
            page.goto(final_url, timeout=60000, wait_until="domcontentloaded")
            print("🔄 进入目标日期数据大盘！")
            time.sleep(5)

            # ================= STEP 5: 动态嗅探总店数标签 =================
            total_count = 999
            try:
                for el in page.locator(':has-text("酒店")').all()[-15:]:
                    text = el.inner_text()
                    match = re.search(r'(?:找到|共)\s*(\d+)\s*家', text)
                    if match:
                        total_count = int(match.group(1))
                        break
                print(f"🎯 飞猪头部面板解析成功：本页面共查找到【{total_count}】家符合要求的酒店。")
            except:
                print("⚠️ 未能提取到总店数标记，将使用全量滚屏触底兜底防御机制。")

            # ================= STEP 6: 拟人化深度滚屏去重爬取模块 =================
            print("\n======================= 📊 飞猪实时全量酒店账单 =======================")

            all_scraped_hotels = {}
            no_new_data_scroll_count = 0
            max_scroll_attempts = 100

            for scroll_step in range(max_scroll_attempts):
                check_and_handle_slider(page)

                hotel_cards_selector = '[class*="hotel-item"], [class*="hotelCard"], [class*="CardContainer"], .hotel-card'
                hotel_cards = page.locator(hotel_cards_selector).all()

                new_data_found_this_turn = False

                for card in hotel_cards:
                    try:
                        name_el = card.locator('[class*="name"], [class*="title"], .hotel-name').first
                        if not name_el.is_visible(): continue
                        hotel_title = name_el.inner_text().replace('\n', ' ').strip()

                        price_el = card.locator('[class*="price"], [class*="num"], [class*="action-price"]').first
                        clean_price = "".join(
                            filter(str.isdigit, price_el.inner_text())) if price_el.is_visible() else "暂无"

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
                                match = re.search(r'hotelId=(\d+)|id=(\d+)', href)
                                if match:
                                    hotel_id = match.group(1) or match.group(2)
                                    break

                        if hotel_id and hotel_id not in all_scraped_hotels:
                            fliggy_detail_url = build_fliggy_detail_url(hotel_id, checkin_date, checkout_date)
                            all_scraped_hotels[hotel_id] = {"name": hotel_title, "price": clean_price,
                                                            "url": fliggy_detail_url}

                            serial_num = len(all_scraped_hotels)
                            print(f"✨ [{serial_num}/{total_count}] 🏨 飞猪酒店: {hotel_title}")
                            print(f"   🆔 阿里ID: {hotel_id:<9} | 💰 实时价: ¥{clean_price:<5}")
                            print(f"   🔗 详情页直达: {fliggy_detail_url}")
                            print("-" * 75)

                            new_data_found_this_turn = True

                            if serial_num >= total_count:
                                print(f"\n🏁 【完美契合】已成功全额追击到飞猪登记的 {total_count} 家酒店，滚轮主动熔断！")
                                break

                    except Exception:
                        continue

                if len(all_scraped_hotels) >= total_count:
                    break

                random_scroll_distance = random.randint(650, 950)
                random_sleep_duration = random.uniform(2.0, 3.5)

                page.evaluate(f"window.scrollBy(0, {random_scroll_distance})")
                time.sleep(random_sleep_duration)

                if not new_data_found_this_turn:
                    no_new_data_scroll_count += 1
                    if no_new_data_scroll_count >= 8:
                        print("🏁 【通知】页面连续多次没有吐出新数据，视为触底，脚本强制收工。")
                        break
                else:
                    no_new_data_scroll_count = 0

            print(f"\n==================================================================\n")
            print(f"🎉 飞猪大捷！最终成功为您抓取到 {len(all_scraped_hotels)} 条完整链接。")
            print(f"==================================================================\n")
            time.sleep(5)

        except Exception as e:
            print(f"❌ 进程遭遇不可抗阻碍: {e}")
        finally:
            context.close()


if __name__ == "__main__":
    scrape_fliggy_complete_system(
        city="厦门",
        hotel_name="全季",
        checkin_date="2026-06-25",
        checkout_date="2026-06-26"
    )
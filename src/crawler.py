from playwright.sync_api import sync_playwright 
from datetime import datetime
import os

class KTCrawler():
    def __init__(self, **kwargs):
        self.url: str = kwargs.get("url")
        self.output_dir: str = kwargs.get("output_dir")
        self.html_filename: str = kwargs.get("html_filename")

        pass
        
        
    
def scrape_korean_spelling(url: str, output_dir: str, html_filename: str = "latest.html") -> str:
    """한국어 어문 규범 웹페이지를 스크래핑하여 HTML과 테이블 이미지를 수집합니다."""
    main_content_area = "div.contArea#printBox"
    try:
        os.makedirs(output_dir, exist_ok=True)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1920, "height": 1080}  # 비율 고정
            )
            page = context.new_page()

            page.goto(url, wait_until="networkidle", timeout=60000)

            # 메인 영역 로드 대기
            page.wait_for_selector(main_content_area, timeout=15000)

            # 화면 비율/확대 고정
            page.evaluate("document.body.style.zoom = '100%'")

            # 드롭다운/팝업/툴팁 숨기기
            page.evaluate("""
            document.querySelectorAll('.dropdown, .popup, .tooltip').forEach(el => {
                el.style.display = 'none';
            });
            """)

            # HTML 저장 (시간 포함 파일명)
            content_html = page.content()
            current_datetime = datetime.now().strftime("%Y%m%d_%H%M%S")
            html_path = os.path.join(output_dir, f"{html_filename}_{current_datetime}.html")

            # with open(html_path, "w", encoding="utf-8") as f:
            #     f.write(content_html)
            # print(f"✅ HTML 저장 완료: {html_path}")

            # 테이블 캡처
            tables = page.query_selector_all(f"{main_content_area} table")
            if tables:
                for idx, table in enumerate(tables, start=1):
                    # 테이블 로드 완료 대기 (행 개수가 1 이상일 때)
                    page.wait_for_function(
                        "(el) => el.rows && el.rows.length > 0", arg=table
                    )

                    img_file = os.path.join(output_dir, f"{idx}.png")
                    table.screenshot(path=img_file)
                    print(f"📸 테이블 {idx} 캡처 완료: {img_file}")
            else:
                print("❌ 테이블을 찾을 수 없습니다.")

            browser.close()
            return content_html

    except Exception as e:
        print(f"❌ 오류 발생: {e}")
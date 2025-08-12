from collections import defaultdict
from playwright.sync_api import sync_playwright
import json
from bs4 import BeautifulSoup


def scrape_korean_spelling(url: str, output_file: str) -> str: 
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()

            # 페이지 접속 및 네트워크 안정 상태까지 대기
            page.goto(url, wait_until="networkidle", timeout=60000)

            # 'div.contArea#printBox' 셀렉터가 로드될 때까지 대기
            page.wait_for_selector("div.contArea#printBox", timeout=15000)

            # HTML로 저장
            content_html = page.content() if page else ""

            with open(output_file, "w", encoding="utf-8") as f:
                f.write(content_html)

            print(f"✅ HTML 데이터 수집 완료: {output_file}")

            browser.close()

            return content_html

    except Exception as e:
        print(f"❌ 오류 발생: {e}")


class KTMeta:
    """
    KT 데이터 메타 정보를 저장하는 클래스.

    각 데이터 항목의 메타 정보를 객체로 관리하며, to_dict() 메서드를 통해 딕셔너리로 변환할 수 있습니다.

    Attributes:
        data_id (str): 데이터 고유 ID
        data_file (str): 데이터 파일명 (예: datafile.jsonl)
        data_title (str): 데이터명 (컨텐츠 제목)
        data_source (str): 데이터 출처
        source_url (str): 출처 상세 URL
        category_main (str): 대분류 
        category_sub (str): 상세 분류
        data_type (list): 데이터 유형 ["text", "image", "table"]
        collected_Date (str): 수집 일자
        data_author (str): 저자/제작자/채널명
        personal_filtering (bool): 개인정보 필터링 여부
        content (str): 내용 (tag 정보를 content_meta에 기록)
        content_meta (dict): content와 conversations 내의 tag 정보를 기록
        copyright (str): 데이터의 저작권 정보
        add_info (dict): 데이터의 부가적인 메타 정보

    Example:
        kt_meta = KTMeta(data_id="1", data_title="예시", content="본문")
        print(kt_meta)
        print(kt_meta.to_dict())
    """

    default_fields = [
        "data_id", "data_file", "data_title", "data_source", "source_url",
        "category_main", "category_sub", "data_type", "collected_date",
        "data_author", "personal_filtering", "content", "content_meta",
        "copyright", "add_info"
    ]

    def __init__(self, html_content, **kwargs):
        self.html_content = html_content

        for field in self.default_fields:
            if field == "data_type":
                default = []
            elif field in ["content_meta", "add_info"]:
                default = {}
            elif field == "personal_filtering":
                default = False
            else:
                default = ""
            setattr(self, field, kwargs.get(field, default))


    def to_dict(self):
        meta_dict = {field: getattr(self, field) for field in self.default_fields}
        meta_dict["data_title"] = self.get_data_title()
        return meta_dict

    def __repr__(self):
        return str(self.to_dict())
    
    def get_data_title(self):
        soup = BeautifulSoup(self.html_content, 'html.parser')
        return soup.title.string if soup.title else ""
        
        
def save_to_jsonl(result):
    ...


def read_html_as_text(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        html_text = f.read()
    return html_text


def main():
    # html_content = scrape_korean_spelling(
    #     url="https://korean.go.kr/kornorms/regltn/regltnView.do#a",
    #     output_file="korean_spellings_raw.html")
    html_path = "korean_spellings_raw.html"
    html_content = read_html_as_text(html_path)

    kt_meta = KTMeta(
        html_content=html_content,
        data_id="1",
        data_file="한글_맞춤법.jsonl",
        data_source="한국어 어문 규범"
        )
    print(kt_meta.to_dict)

    # save_to_jsonl(kt_meta)

if __name__ == "__main__":
    main()

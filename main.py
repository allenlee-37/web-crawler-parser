import shutil
from pathlib import Path
import re
from urllib.parse import urljoin
import requests
import os
from collections import defaultdict
from playwright.sync_api import sync_playwright
import json
from bs4 import BeautifulSoup
from dataclasses import dataclass, field, asdict, fields
from collections import defaultdict


import os
from playwright.sync_api import sync_playwright

def scrape_korean_spelling(url: str, output_dir: str, html_filename: str = "latest.html") -> str:
    try:
        os.makedirs(output_dir, exist_ok=True)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()

            page.goto(url, wait_until="networkidle", timeout=60000)
            page.wait_for_selector("div.contArea#printBox", timeout=15000)

            # HTML 저장 (덮어쓰기)
            content_html = page.content()
            with open(html_filename, "w", encoding="utf-8") as f:
                f.write(content_html)
            print(f"✅ HTML 저장 완료(덮어쓰기): {html_filename}")

            # 모든 테이블 캡처 (1.png, 2.png, ...)
            tables = page.query_selector_all("div.contArea#printBox table")
            if tables:
                for idx, table in enumerate(tables, start=1):
                    img_file = os.path.join(output_dir, f"{idx}.png")
                    table.screenshot(path=img_file)
                    print(f"📸 테이블 {idx} 캡처 완료: {img_file}")
            else:
                print("❌ 테이블을 찾을 수 없습니다.")

            browser.close()

            return content_html

    except Exception as e:
        print(f"❌ 오류 발생: {e}")

# 예시 실행
# scrape_korean_spelling("https://korean.go.kr/kornorms/regltn/regltnView.do#a177", "./results")


def save_to_jsonl(kt_meta, output_dir):
    import json
    # kt_meta가 dict가 아니면 to_dict()로 변환
    data = kt_meta.to_dict() if hasattr(kt_meta, "to_dict") else kt_meta
    save_path = f"{output_dir}/{kt_meta.data_file}"
    with open(save_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False) + "\n")

def remove_empty_values(d):
    return {k: v for k, v in d.items() if (k == "info" or v not in (None, "", [], {}, set()))}

def clean_img_size(d):
    if "img_size" in d and d["img_size"] == {"width": None, "height": None}:
        del d["img_size"]
    return d

@dataclass
class ImgMeta:
    type: str = "" # tag 유형 (image, table, chart, formula, code, footnote, audio)
    file_name: str = ""
    img_size: dict = field(default_factory=dict)
    bbox: dict = field(default_factory=dict)
    title: str = ""
    caption: str = ""
    info: str = ""    

    def to_dict(self):
        data = {
            "type": self.type,
            "file_name": self.file_name,
            "img_size": self.img_size,
            "bbox": self.bbox,
            "title": self.title,
            "caption": self.caption,
            "info": self.info,
            }
        processed_data = remove_empty_values(data)
        result_dict = clean_img_size(processed_data)
        return result_dict


@dataclass
class TableMeta:
    type: str
    file_name: str 
    img_size: dict
    bbox: dict
    text: str
    info: str
    caption: str 
    
    def to_dict(self):
        data = {
            "type": self.type,
            "file_name": self.file_name,
            "img_size": self.img_size,
            "bbox": self.bbox,
            "text": self.text,
            "info": self.info,
            "caption": self.caption,
            }
        processed_data = remove_empty_values(data)
        result_dict = clean_img_size(processed_data)
        return result_dict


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
        collected_date (str): 수집 일자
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
        self.data_id = str(kwargs.get("data_id"))
        self.data_source = kwargs.get("data_source")
        self.source_url = kwargs.get("source_url")  # ← 추가
        self.category_main = kwargs.get("category_main")
        self.category_sub = kwargs.get("category_sub")
        self.data_type = kwargs.get("data_type")
        self.collected_date = kwargs.get("collected_date")
        self.data_author = kwargs.get("data_author")
        self.personal_filtering = kwargs.get("personal_filtering")
        self.copyright = kwargs.get("copyright")
        self.add_info = kwargs.get("add_info")
        self.output_dir = kwargs.get("output_dir")

        self.data_title = self.get_data_title()
        self.data_type = self.get_data_type()
        self.data_file = self.get_data_file()
        self.content = self.get_content()

    def to_dict(self):
        # meta dict 으로 변환한다
        meta_dict = {field: getattr(self, field) for field in self.default_fields}
        return meta_dict

    def __repr__(self):
        return str(self.to_dict())
    
    def main_content(self):
        soup = BeautifulSoup(self.html_content, 'html.parser')
        return soup.find('div', class_='contArea', id='printBox')

    def get_data_file(self):
        return f"{self.category_main}_{self.data_author}_{int(self.data_id):02d}_{self.data_title}.jsonl"
    
    def get_data_title(self):
        soup = BeautifulSoup(self.html_content, 'html.parser')
        return soup.title.string if soup.title else ""
    
    def get_data_type(self):
        content = self.main_content()
        result = []
        if content is None:
            return
        soup = BeautifulSoup(str(content), 'html.parser')
        if soup.get_text(strip=True):
            result.append("text")
        if soup.find('img', src=True):
            result.append("image")
        if soup.find('table'):
            result.append("table")
        return result

    def get_content(self, base_url="https://korean.go.kr/"):
        content_save_dir = f"{self.output_dir}/images/{int(self.data_id):02d}"
        img_save_dir = f"{content_save_dir}/image"
        html = self.main_content()
        if html is None:
            return ""
        soup = BeautifulSoup(str(html), 'html.parser')
        os.makedirs(img_save_dir, exist_ok=True)

        tags = list(soup.find_all(['img', 'table']))
        content_meta = {}

        table_id = 1
        for idx, tag in enumerate(tags, 1):
            filename = ""
            
            tag_name = f"tag_{int(self.data_id):04d}_{idx:04d}"
            if tag.name == "img":
                src = tag.get('src', '').split(';')[0]
                ext = os.path.splitext(src)[-1] or ".png"
                filename = f"{tag_name}{ext}"
                save_path = os.path.join(img_save_dir, filename)
                img_url = urljoin(base_url, src)
                try:
                    resp = requests.get(img_url, timeout=10)
                    resp.raise_for_status()
                    with open(save_path, "wb") as f:
                        f.write(resp.content)

                    img_meta = ImgMeta(
                        type="image",
                        file_name=str(Path(*Path(save_path).parts[1:])),
                        img_size={"width": tag.get("width"), "height": tag.get("height")},
                        bbox={},
                        title=tag.get("title", ""),
                        caption=tag.get("caption", ""),
                        info=tag.get("info", ""),
                        )
                    meta = img_meta.to_dict()

                except Exception as e:
                    meta = {"file_error"}
                    print("ImgMeta error:", e)
                tag.replace_with(f" {tag_name} ")
            elif tag.name == "table":
                # 기존 파일 경로
                old_table_img_path = f"{self.output_dir}/{table_id}.png"

                # 새 디렉토리 경로
                new_table_img_save_dir = f"{content_save_dir}/table/"
                os.makedirs(new_table_img_save_dir, exist_ok=True)  # 디렉토리 없으면 생성

                # 새 파일 이름 지정
                new_file_name = f"{tag_name}.png"
                new_table_img_path = os.path.join(new_table_img_save_dir, new_file_name)

                # 파일 이동 및 이름 변경
                shutil.move(old_table_img_path, new_table_img_path)

                table_meta = TableMeta(
                        type="table",
                        file_name = str(Path(*Path(new_table_img_path).parts[1:])),
                        img_size={"width": tag.get("width"), "height": tag.get("height")},
                        bbox={},
                        text=str(tag),
                        info="html",
                        caption=tag.get("caption", ""),
                )
                meta = table_meta.to_dict()
                tag.replace_with(f" {tag_name} ")
                table_id += 1
            content_meta[tag_name] = meta

        self.content_meta = content_meta

        content = str(soup.get_text())
        content = re.sub(r'\n{3,}', '\n\n', content).strip()
        content = re.sub(r'\s*([.…]{2,})\s*', r'\1', content)
        content = re.sub(r'(\w)…(\w)', r'\1 … \2', content)
        content = re.sub(r'[ \t\u00A0\u2000-\u200B\u202F\u205F\u3000]+', ' ', content)

        return content

    # content_meta: tag로 전환된 것의 정보 저장 (이미지와 테이블로 분리)

    # content_meta의 이미지 처리 부분

    # content_meta의 테이블 처리 부분



def main():
    output_dir = "tester"
    data_id = 1
    url="https://korean.go.kr/kornorms/regltn/regltnView.do#a"

    html_content = scrape_korean_spelling(
        url=url,
        output_dir=output_dir
        )
    
    kt_meta = KTMeta(
        html_content=html_content,
        data_id=data_id,
        # data_file="",
        data_source="한국어 어문 규범",
        source_url=url, # 필수 x
        category_main="인문",
        category_sub="언어", # 필수 x
        data_type=[],
        collected_date="2025.08.12",
        data_author="국립국어원", # 필수 x
        personal_filtering=False, # 필수 x
        copyright="공공누리1유형",
        add_info={},
        output_dir=output_dir
        )
    # print(kt_meta.to_dict()['content'])

    save_to_jsonl(kt_meta, output_dir)

if __name__ == "__main__":
    main()

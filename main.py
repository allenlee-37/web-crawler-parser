import yaml
import json
import os
import re
import shutil
from collections import defaultdict
from pathlib import Path
from urllib.parse import urljoin
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from dataclasses import dataclass, field
from playwright.sync_api import sync_playwright


# ====== 유틸리티 =======
def remove_empty_values(d: dict) -> dict:
    """빈 값의 키를 삭제합니다
    
    info key는 데이터 정합성 검사에 필요하여 제외
    """
    return {k: v for k, v in d.items() if (k == "info" or v not in (None, "", [], {}, set()))}

def clean_img_size(d: dict) -> dict:
    """이미지 사이즈가 발견되지 않을 경우 key 값에서 삭제합니다.
    """
    if "img_size" in d and d["img_size"] == {"width": None, "height": None}:
        del d["img_size"]
    return d


# ====== 데이터 모델 클래스 ======  
@dataclass
class ImgMeta:  
    """HTML img 태그의 메타데이터를 저장하는 데이터 클래스.
    
    웹 크롤링 시 수집된 이미지 정보를 구조화하여 저장하고,

    JSONL 형태로 변환하기 위한 메타데이터를 관리합니다.
    """
    type: str = ""
    file_name: str = ""
    img_size: dict = field(default_factory=dict)
    bbox: dict = field(default_factory=dict)
    title: str = ""
    caption: str = ""
    info: str = ""    

    def to_dict(self) -> dict:
        """객체를 딕셔너리로 변환하여 JSONL 저장에 적합한 형태로 반환.

        빈 값 제거 및 이미지 크기 정보 정리를 수행합니다.
        """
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
    """HTML table 태그의 메타데이터를 저장하는 데이터 클래스.
    """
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


# ====== KT meta 클래스 ======
class KTMeta:
    """scraping된 문서의 메타데이터를 저장하는 데이터 클래스.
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


# ====== 기능 함수 ======

def scrape_korean_spelling(url: str, output_dir: str, html_filename: str = "latest.html") -> str:
    """한국어 어문 규범 웹페이지를 스크래핑하여 HTML과 테이블 이미지를 수집합니다."""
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
            page.wait_for_selector("div.contArea#printBox", timeout=15000)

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

            with open(html_path, "w", encoding="utf-8") as f:
                f.write(content_html)
            print(f"✅ HTML 저장 완료: {html_path}")

            # 테이블 캡처
            tables = page.query_selector_all("div.contArea#printBox table")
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


def save_to_jsonl(kt_meta, output_dir):
    """KTMeta 객체를 JSONL 형식으로 파일에 저장합니다.
    
    KTMeta 객체의 메타데이터를 딕셔너리로 변환한 후,
    JSON Lines 형식으로 지정된 디렉토리에 저장합니다.
    파일명은 KTMeta.data_file 속성에서 자동으로 생성됩니다.
    
    Args:
        kt_meta (KTMeta): 저장할 메타데이터를 포함한 KTMeta 객체
        output_dir (str): JSONL 파일을 저장할 디렉토리 경로
        
    Note:
        - 파일은 UTF-8 인코딩으로 저장됩니다
        - JSON 출력 시 ensure_ascii=False로 한글 문자를 그대로 유지합니다
        - 기존 파일이 있으면 덮어쓰기됩니다
    """
    # kt_meta가 dict가 아니면 to_dict()로 변환
    data = kt_meta.to_dict() if hasattr(kt_meta, "to_dict") else kt_meta
    save_path = f"{output_dir}/{kt_meta.data_file}"
    with open(save_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False) + "\n")


# ====== main 함수 및 실행부 ======
def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    for idx, (page_name, url) in enumerate(config['url'].items()):
        output_dir = page_name

        html_content = scrape_korean_spelling(url=url,output_dir=output_dir)

        kt_meta = KTMeta(
            html_content=html_content,
            data_id=idx+1,
            data_source=config['data_source'],
            source_url=url, # 필수 x
            category_main=config['category_main'],
            category_sub=config['category_sub'], # 필수 x
            data_type=[],
            collected_date=config['collected_date'],
            data_author=config['data_author'], # 필수 x
            personal_filtering=False, # 필수 x
            copyright=config['copyright'],
            add_info={},
            output_dir=output_dir
            )
        # print(kt_meta)

        save_to_jsonl(kt_meta, output_dir)
        # break

    """
    output_dir = "한글 맞춤법"
    data_id = 1
    url="https://korean.go.kr/kornorms/regltn/regltnView.do#a"

    # url을 꺼내서 저장해주기도 합니다. 
    html_content = scrape_korean_spelling(
        url=url,
        output_dir=output_dir
        )
    
    kt_meta = KTMeta(
        html_content=html_content,
        data_id=data_id,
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

    save_to_jsonl(kt_meta, output_dir)
    """


if __name__ == "__main__":
    main()

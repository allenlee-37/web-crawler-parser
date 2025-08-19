import requests
import html

from bs4 import BeautifulSoup, NavigableString
import os
import re
import shutil
from pathlib import Path
from .datamodels import ImgMeta, TableMeta
from urllib.parse import urljoin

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
        self.page_name = kwargs.get("page_name") 

        self.data_title = self.get_data_title()
        self.data_type = self.get_data_type()
        self.file_path = self.get_file_path()
        self.data_file = self.get_file_path()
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

    def get_file_path(self):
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
        content_save_dir = f"{self.output_dir}/images/{int(self.data_id):02d}" # 콘텐츠 저장할 공간
        img_save_dir = f"{content_save_dir}/image" # 이미지를 저장할 곳
        table_img_save_dir = f"{content_save_dir}/table/" # 테이블 저장할 곳

        html = self.main_content() # 파싱할 html
        soup = BeautifulSoup(str(html), 'html.parser') # BeautifulSoup 객체
        
        # 테이블, 이미지 저장 폴더 각자 생성
        os.makedirs(img_save_dir, exist_ok=True)
        os.makedirs(table_img_save_dir, exist_ok=True)

        content_tags = list(soup.find_all(['img', 'table'])) # 모든 컨텐츠 태그
        content_meta = {}

        # 이미지 태그 부여 및 저장
        for idx, tag in enumerate(content_tags, 1):
            tag_name = f"tag_{int(self.data_id):04d}_{idx:04d}"
            if tag.name == 'img':
                src = tag.get('src', '').split(';')[0] # src 추출
                ext = os.path.splitext(src)[-1] or ".png" # 확장자 추출
                filename = f"{tag_name}{ext}" # 파일 이름 생성
                save_path = os.path.join(img_save_dir, filename) # 저장 경로 지정
                img_url = urljoin(base_url, src) # 요청할 url 생성
                try:
                    resp = requests.get(img_url, timeout=10)
                    resp.raise_for_status()
                    
                    # 이미지 저장
                    with open(save_path, "wb") as f:
                        f.write(resp.content) 
                    
                    # 이미지 메타 생성
                    img_meta = ImgMeta(
                        type="image",
                        file_name=str(Path(*Path(save_path).parts[-4:])),
                        img_size={"width": tag.get("width"), "height": tag.get("height")},
                        bbox={},
                        title=tag.get("title", ""),
                        caption=tag.get("caption", ""),
                        info=tag.get("info", ""),
                        )
                    meta = img_meta.to_dict()
                except Exception as e:
                    meta = {"file_error"}
                    print("ImgMeta error: ", e)
                content_meta[tag_name] = meta
                # tag.replace_with(f" <{tag_name}> ") # 이미지 태그들 삭제
                tag.replace_with(NavigableString(f"<{tag_name}>"))

        # 테이블 태그 작업
        table_id = 1
        for idx, tag in enumerate(content_tags, 1):
            tag_name = f"tag_{int(self.data_id):04d}_{idx:04d}"
            if tag.name == "table":
                old_table_img_path = f"output/{table_id}.png"
                table_img_path = f"{table_img_save_dir}/{tag_name}.png"
                shutil.move(old_table_img_path, table_img_path)
                table_meta = TableMeta(
                        type="table",
                        file_name=str(Path(*Path(table_img_path).parts[-4:])),
                        img_size={"width": tag.get("width"), "height": tag.get("height")},
                        bbox={},
                        text=str(tag),
                        info="html",
                        caption=tag.get("caption", ""),
                )
                meta = table_meta.to_dict()
                tag.replace_with(f" <{tag_name}> ")
                content_meta[tag_name] = meta
                table_id += 1

        def restore_tag_entities(text):
            if isinstance(text, str):
                return re.sub(r'&lt;(tag_\d+_\d+)&gt;', r'<\1>', text)
            return text

        def restore_tag_entities_dict(d):
            # 딕셔너리의 모든 value에 대해 치환 적용
            for k, v in d.items():
                if isinstance(v, dict):
                    d[k] = restore_tag_entities_dict(v)
                else:
                    d[k] = restore_tag_entities(v)
            return d

        # content_meta에 적용
        content_meta = restore_tag_entities_dict(content_meta)
        self.content_meta = content_meta

        content = str(soup.get_text())
        content = restore_tag_entities(content)
        content = re.sub(r'\n{3,}', '\n\n', content).strip()
        content = re.sub(r'\s*([.…]{2,})\s*', r'\1', content)
        content = re.sub(r'(\w)…(\w)', r'\1 … \2', content)
        content = re.sub(r'[ \t\u00A0\u2000-\u200B\u202F\u205F\u3000]+', ' ', content)

        return content


class CustomKTMeta(KTMeta):
    def get_file_path(self):
        return f"{self.category_main}_{self.data_author}_{int(self.data_id):02d}_{self.data_title}-{self.page_name}.jsonl"

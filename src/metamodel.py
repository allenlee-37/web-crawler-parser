import requests

from bs4 import BeautifulSoup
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
                    print("ImgMeta error:", e)
                tag.replace_with(f" <{tag_name}> ")
            elif tag.name == "table":
                # 기존 파일 경로
                old_table_img_path = f"{self.output_dir}/{table_id}.png"

                # 새 디렉토리 경로
                new_table_img_save_dir = f"{content_save_dir}/table/"
                os.makedirs(new_table_img_save_dir, exist_ok=True)  # 디렉토리 없으면 생성

                # 새 파일 이름 지정
                filename = f"{tag_name}.png"
                table_img_path = os.path.join(new_table_img_save_dir, filename)

                # 파일 이동 및 이름 변경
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
                tag.replace_with(f"<{tag_name}> ")
                table_id += 1
            content_meta[tag_name] = meta

        self.content_meta = content_meta

        content = str(soup.get_text())
        content = re.sub(r'\n{3,}', '\n\n', content).strip()
        content = re.sub(r'\s*([.…]{2,})\s*', r'\1', content)
        content = re.sub(r'(\w)…(\w)', r'\1 … \2', content)
        content = re.sub(r'[ \t\u00A0\u2000-\u200B\u202F\u205F\u3000]+', ' ', content)

        return content


class CustomKTMeta(KTMeta):
    def get_file_path(self):
        return f"{self.category_main}_{self.data_author}_{int(self.data_id):02d}_{self.data_title}-{self.page_name}.jsonl"

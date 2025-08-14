from dataclasses import dataclass, field
from .utils import remove_empty_values, clean_img_size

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
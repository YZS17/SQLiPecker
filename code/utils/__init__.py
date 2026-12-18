# 导入项目核心工具

# SQL注入检测相关


# 实用工具
from utils.prompt_select import prompt_select, prompt_ask
try:
    from utils.spinner import Spinner
except ImportError:
    pass

from utils.result_determination import result_determination
from utils.task_handler import main_task_entry, mainTaskCompleter
try:
    from utils.trans_jpg2txt import trans_jpg2txt
except ImportError:
    pass


# 版本信息
__version__ = "1.1.0"

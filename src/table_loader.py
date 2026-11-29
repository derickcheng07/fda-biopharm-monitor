import os
from pathlib import Path
import pandas as pd
from sqlalchemy import MetaData, Table, create_engine
from sqlalchemy.dialects.postgresql import insert

def get():
    pg_user = 
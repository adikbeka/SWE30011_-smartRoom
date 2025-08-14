from sqlalchemy import create_engine, Column, Integer, Float, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import datetime

Base = declarative_base()

class SensorData(Base):
    __tablename__ = 'sensor_data'
    id = Column(Integer, primary_key=True, autoincrement=True)
    temperature = Column(Float)
    humidity = Column(Float)
    pressure = Column(Float)
    co2 = Column(Float)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

def init_db():
    try:
        engine = create_engine('sqlite:///sensorsdb.sqlite')
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine)
        return Session()

    except Exception as ex:
        print(f"Error Initializing DB : {ex}")
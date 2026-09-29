import urllib.request
import soundata

ds = soundata.initialize('urbansound8k', data_home='data/UrbanSound8K')
ds.download()
ds.validate()
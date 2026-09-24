import matplotlib.pyplot as plt
import OpenMuse
import pandas as pd

with open("data.txt", "r", encoding="utf-8") as f:
    messages = f.readlines()

data = OpenMuse.decode_rawdata(messages)

df = data["ACCGYRO"]

print(df.head())
print(df.columns)
print(df.dtypes)

df.plot(
    x="time",
    y=["ACC_X", "ACC_Y", "ACC_Z", "GYRO_X", "GYRO_Y", "GYRO_Z"],
    subplots=True,
    figsize=(12, 10),
    sharex=True,
)

plt.tight_layout()
plt.show()

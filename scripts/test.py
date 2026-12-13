import config, f1_utils
weather = f1_utils.get_weather_data()
print("rows:", len(weather))
print(weather.tail(3)[["Time", "TrackTemp", "AirTemp"]])
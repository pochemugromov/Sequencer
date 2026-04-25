from pythonosc.udp_client import SimpleUDPClient
import queue

# ------------------------
# Настройка OSC клиента
# ------------------------
client = SimpleUDPClient("127.0.0.1", 8888)

# ------------------------
# Константы секвенсора
# ------------------------
_VELOCITY_BOUNDS = (0, 127)
_PAN_BOUNDS = (-1.0, 1.0)
_PITCH_BOUNDS = (0, 127)
_FX_MIX_BOUNDS = (0.0, 1.0)

def normalize_velocity(v):
    return max(0, min(1, v / _VELOCITY_BOUNDS[1]))

def normalize_pan(p):
    return (p + 1) / 2  # -1..1 -> 0..1

def normalize_fx_mix(fx):
    return max(0, min(1, fx))  # уже 0..1, но на всякий случай

# ------------------------
# Очередь для данных
# ------------------------
data_queue = queue.Queue()

class OSCSender:
	def send_note(self, instrument: int, pitch: int, velocity: int, pan: float, delay_mix: float) -> None:
		vol = normalize_velocity(velocity)
		pan_norm = normalize_pan(pan)
		delay_mix_norm = normalize_fx_mix(delay_mix)
		params_to_send = [instrument, float(pitch), vol, pan_norm, delay_mix_norm]
		client.send_message("/test", params_to_send)
		print(f"Отправлено OSC /test = {params_to_send} (pitch={pitch})")


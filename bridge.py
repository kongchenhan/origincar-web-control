import math

STOP_TIMEOUT = .40
# STM32 Akm_Car geometry in robot_select_init.h, in metres.
AXLE = .144
TRACK = .162
LEFT_LIMIT, RIGHT_LIMIT = 18, 23  # 1590 us center, 800–2200 us servo range

def command(keys,age):
    if not 0 <= age < STOP_TIMEOUT or not isinstance(keys,list) or len(keys) not in (3,4):
        return 0,0
    d,t,s=keys[:3]
    # Original three-field clients use full steering for A/D.
    degrees=keys[3] if len(keys)==4 else 15
    if any(type(x)!=int for x in keys) or abs(d)!=1 or abs(t)>1 or not 5<=s<=65:
        return 0,0
    v=d*s/100
    if not 0<=degrees<=(RIGHT_LIMIT if t<0 else LEFT_LIMIT):
        return 0,0
    if not t or not degrees:
        return v,0.0
    # Invert Vz_to_Akm_Angle for the right front wheel. Signed v also
    # reverses yaw rate when backing up without flipping the wheel angle.
    radius = AXLE / math.tan(math.radians(t * degrees)) - TRACK / 2
    # Round to the nearest mrad/s. A tiny margin avoids losing a unit
    # when the serial driver truncates angular.z * 1000 toward zero.
    # Round toward center at the right stop to avoid exceeding 2200 us.
    yaw_mrad = 1000 * v / radius
    raw = math.trunc(yaw_mrad) if t < 0 and degrees == RIGHT_LIMIT else round(yaw_mrad)
    return v, raw / 1000 + math.copysign(1e-9, raw)


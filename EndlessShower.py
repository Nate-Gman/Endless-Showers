#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EndlessShower.py -- Recirculating Greywater Shower System Digital Twin

Standalone monolith: builds, animates, and simulates a high-performance
recirculating greywater shower system. 4 modes: STALL, TUB, HOUSE, SIM.
Dependencies: numpy, pygame. Run: python EndlessShower.py
"""
import math, os, warnings
warnings.filterwarnings("ignore")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import numpy as np
import pygame

# === SECTION 1: ENGINEERING SPECIFICATION (mm / SI) ===

STALL = {"pan_w_mm":900,"pan_d_mm":900,"pan_h_mm":120,"stall_h_mm":2200,
    "tank_w_mm":450,"tank_d_mm":450,"tank_h_mm":280,"tank_cap_gal":1.5,
    "head_d_mm":200,"head_h_mm":80,"head_mount_h_mm":2000,"flow_gpm":4.5,"spray_holes":68,
    "pipe_od_mm":22,"pipe_id_mm":19,"pipe_insul_t_mm":8}

TUB = {"tub_w_mm":1500,"tub_d_mm":800,"tub_h_mm":550,"tub_soak_depth_mm":420,
    "tub_cap_gal":45,"buffer_w_mm":600,"buffer_d_mm":600,"buffer_h_mm":350,
    "buffer_cap_gal":5.0,"head_d_mm":220,"head_mount_h_mm":2100,"flow_gpm":5.0,
    "pipe_od_mm":25,"pipe_id_mm":22,"pipe_insul_t_mm":10}

HOUSE = {"building_w_mm":18000,"building_d_mm":12000,"building_h_mm":4200,
    "stalls":12,"stall_w_mm":1200,"stall_d_mm":1200,"stall_h_mm":2400,
    "eq_tank_d_mm":3000,"eq_tank_h_mm":2500,"eq_tank_cap_gal":1500,
    "skid_w_mm":2000,"skid_d_mm":1500,"skid_h_mm":1800,
    "manifold_d_mm":75,"manifold_len_mm":16000,
    "stall_flow_gpm":4.0,"total_flow_gpm":48.0,"daily_capacity_gpd":8000,
    "riser_d_mm":22,"riser_h_mm":2400}

FILTRATION = {"stages":5,"pre_filter_micron":50,"pre_filter_d_mm":80,"pre_filter_h_mm":200,
    "pre_filter_life_days":30,"carbon_d_mm":80,"carbon_h_mm":250,"carbon_life_days":90,
    "micro_micron":0.1,"micro_d_mm":65,"micro_h_mm":220,"micro_life_days":180,
    "ultra_micron":0.02,"ultra_d_mm":90,"ultra_h_mm":300,"ultra_life_days":180,
    "uv_d_mm":55,"uv_h_mm":350,"uv_wavelength_nm":254,"uv_dose_mj_cm2":40,"uv_life_hours":9000,
    "tube_od_mm":120,"tube_id_mm":110,"tube_h_mm":1200,"tube_material":"SS 316L",
    # Reverse-flow backwash self-cleaning design
    "backwash_flow_gpm":3.0,"backwash_duration_s":20,"backwash_interval_min":30,
    "backwash_drain_open":True,"backwash_reverse_valves":2,
    "backwash_water_source":"buffer_tank",
    # Internal stainless steel mesh cartridge for mechanical + chemical wash
    "mesh_cartridge_material":"SS 316L woven mesh",
    "mesh_layers":5,"mesh_pore_sizes_um":[50,25,10,5,1],
    "mesh_cartridge_od_mm":105,"mesh_cartridge_id_mm":30,
    "chemical_wash":"Optional citric acid + chelating agent soak during backwash",
    "chemical_wash_interval_days":30,"chemical_wash_duration_s":60,
    "chemical_wash_reservoir_ml":50,
    "self_cleaning":True,"backwash_recovery_pct":95.0,
    "filter_orientation":"vertical (top-entry, bottom-drain for backwash)"}

PUMP = {"type":"Centrifugal VFD submersible","d_mm":120,"h_mm":180,
    "rated_gpm":5.5,"rated_psi":35.0,"power_w":250,"voltage":120,
    "variable_speed":True,"min_gpm":1.0,"max_gpm":6.0}

HEATER = {"type":"Inline tankless electric induction","pipe_d_mm":35,"pipe_h_mm":280,
    "coil_d_mm":55,"coil_turns":42,"power_kw":1.8,"target_temp_f":102.0,
    "temp_range_min_f":95.0,"temp_range_max_f":105.0,"inlet_temp_f":78.0,
    "efficiency":0.96,"voltage":240}

CONTROLS = {"fresh_makeup_gal":0.15,"overflow_to_sewer":True,"backflow_preventer":True,
    "air_gap":True,"auto_disinfect":True,"purple_pipe":True,"nsf_350_equiv":True,
    "modes":["FRESH","RECIRC","BACKFLUSH","PURGE","STANDBY"]}

# --- Electrical Schematic ---
ELECTRICAL = {
    "main_panel_v": 240, "branch_v": 120,
    "circuits": [
        {"name":"Pump Circuit","voltage":120,"breaker_a":15,"load_w":250,"wire_awg":12},
        {"name":"Heater Circuit","voltage":240,"breaker_a":20,"load_w":1800,"wire_awg":10},
        {"name":"UV Circuit","voltage":120,"breaker_a":5,"load_w":40,"wire_awg":14},
        {"name":"Sensor/Control Circuit","voltage":120,"breaker_a":5,"load_w":15,"wire_awg":14},
        {"name":"Valve Circuit","voltage":24,"breaker_a":3,"load_w":10,"wire_awg":16},
    ],
    "gfcis": ["Pump","Heater","UV"],  # GFCI-protected circuits (wet location)
    "ground": "Equipment grounding conductor with all metal parts bonded",
    "disconnect": "Main disconnect within sight of shower enclosure",
}

# --- Sensors ---
SENSORS = {
    "level": {"type":"Ultrasonic","range_mm":0-300,"accuracy_mm":2,"unit":"mm"},
    "turbidity": {"type":"NTU","range":0-100,"accuracy":0.1,"unit":"NTU","alert":10.0},
    "conductivity": {"type":"Conductivity","range_us":0-2000,"accuracy":10,"unit":"uS/cm","alert":1500},
    "temperature": {"type":"Thermistor","range_f":32-185,"accuracy_f":0.5,"unit":"F"},
    "flow": {"type":"Paddle wheel","range_gpm":0.5-8,"accuracy":0.1,"unit":"GPM"},
    "pressure": {"type":"Transducer","range_psi":0-60,"accuracy":0.5,"unit":"PSI"},
}

# --- Soap/Essence Filtration ---
SOAP_FILTRATION = {
    "soap_essence_target_ppm": 15,      # target residual soap essence (ppm) - clean but not sterile
    "soap_removal_per_pass": 0.35,       # 35% of soap removed per filter pass
    "carbon_soap_absorption": 0.45,      # activated carbon absorbs 45% of surfactants
    "ultrafilter_soap_rejection": 0.80,  # ultrafilter rejects 80% of remaining surfactants
    "overall_soap_removal": 0.90,        # combined: 90% soap removal per full cycle
    "skin_safe_residual": True,          # residual is skin-safe, not too much
    "self_cleaning": True,               # filters self-clean via backflush
    "biofilm_control": "UV + periodic heat sanitize 160F",
    "odor_control": "Activated carbon + ozone injection option",
}

# --- Control State Machine ---
CONTROL_STATES = [
    "FRESH",     # Initial fill from fresh water supply
    "RECIRC",    # Recirculating mode - main operation
    "BACKFLUSH", # Auto-backflush cleaning cycle
    "PURGE",     # Emergency purge to sewer
    "STANDBY",   # Idle / between users
    "DISINFECT", # Auto-disinfection cycle between users (UV boost)
]

# --- Spray Modes ---
SPRAY_MODES = [
    {"name":"Rainfall","flow_mult":1.0,"pattern":"wide_droplet","desc":"Gentle wide coverage"},
    {"name":"Massage","flow_mult":1.2,"pattern":"pulsing_concentrated","desc":"Pulsing concentrated jets"},
    {"name":"Mist","flow_mult":0.6,"pattern":"fine_mist","desc":"Fine cooling mist"},
    {"name":"Power","flow_mult":1.3,"pattern":"high_pressure","desc":"High-pressure rinse"},
]

# --- Heat Recovery Loop ---
HEAT_RECOVERY = {
    "type": "Counter-flow heat exchanger (drain water -> inlet water)",
    "effectiveness": 0.65,             # 65% sensible heat recovery from drain water
    "drain_temp_in_f": 98.0,            # drain water temp after use
    "drain_temp_out_f": 82.0,           # cooled drain water after heat exchanger
    "inlet_temp_in_f": 72.0,            # fresh/buffer water entering heat exchanger
    "inlet_temp_out_f": 82.0,           # preheated water leaving heat exchanger
    "material": "Double-wall brazed plate, SS 316L",
    "insulation": "Closed-cell foam 25mm",
}

# --- Per-User Water Isolation Protocol (Public Facilities) ---
ISOLATION = {
    "protocol": "SINGLE-USER CYCLE — each stall is an independent closed loop",
    "no_cross_sharing": True,           # water NEVER shared between users or stalls
    "per_user_fill_gal": 1.5,           # fresh water fill per user session
    "per_user_drain_gal": 1.5,          # water discarded to sewer after each user
    "disinfect_between_users": True,    # UV boost + heat sanitize between users
    "disinfect_duration_s": 30,         # seconds of UV boost between users
    "disinfect_temp_f": 160,            # heat sanitize temp between users
    "drain_after_user": True,           # full drain to sewer after each user
    "refill_fresh_per_user": True,      # fresh fill for every new user
    "central_eq_tank_purpose": "Pre-heated FRESH water storage + filter backflush waste collection — NOT shared recycled water",
    "stall_independent_loop": True,     # each stall has own pump, filter, heater, buffer tank
    "manifold_purpose": "Fresh water distribution + waste collection — NOT recycled water sharing",
    "residential_mode": "Same loop reused within household — disinfect daily, not per-user",
    "water_disposal": "After use: drain to sewer, then refill fresh for next user",
    "prolonged_shower_benefit": "Water is processed on-site during use, then discarded — enables unlimited shower duration at minimal water cost",
}

# --- Vandal-Resistant Enclosure (Public Facility) ---
VANDAL = {
    "panel_material": "12ga stainless steel 304",
    "fasteners": "Tamper-resistant Torx (pin-in)",
    "pipe_protection": "Recessed piping behind 16ga SS access panels",
    "showerhead": "Vandal-proof institutional solid brass, locked thread",
    "controls": "Recessed touch panel with polycarbonate shield",
    "drain": "Heavy-duty stainless grate, welded frame",
    "glass": "1/2\" tempered safety glass with anti-shatter film",
    "finish": "Electropolished for easy cleaning",
    "warranty": "10-year structural, 2-year components",
}

# --- Filter Replacement Schedule ---
FILTER_SCHEDULE = [
    {"stage":"Pre-filter (50um)","interval_days":30,"cost_usd":8,"time_min":5,"tool":"Twist-off cartridge"},
    {"stage":"Activated carbon","interval_days":90,"cost_usd":22,"time_min":10,"tool":"Twist-off cartridge"},
    {"stage":"Microfilter (0.1um)","interval_days":180,"cost_usd":45,"time_min":15,"tool":"Sanitary housing wrench"},
    {"stage":"Ultrafilter (0.02um)","interval_days":180,"cost_usd":85,"time_min":20,"tool":"Sanitary housing wrench"},
    {"stage":"UV lamp","interval_days":365,"cost_usd":35,"time_min":10,"tool":"Twist-lock lamp sleeve"},
]

# --- Bill of Materials (single stall unit) ---
BOM_STALL = [
    {"item":"Shower pan (HDPE)","qty":1,"unit_cost":85,"total":85},
    {"item":"Glass enclosure (1/2\" tempered)","qty":1,"unit_cost":320,"total":320},
    {"item":"Showerhead (chrome, 68-nozzle)","qty":1,"unit_cost":45,"total":45},
    {"item":"Buffer tank (HDPE 1.5gal)","qty":1,"unit_cost":35,"total":35},
    {"item":"Filter tube (SS 316L, 5-stage)","qty":1,"unit_cost":180,"total":180},
    {"item":"Pre-filter cartridge (50um)","qty":1,"unit_cost":8,"total":8},
    {"item":"Activated carbon cartridge","qty":1,"unit_cost":22,"total":22},
    {"item":"Microfilter cartridge (0.1um)","qty":1,"unit_cost":45,"total":45},
    {"item":"Ultrafilter membrane (0.02um)","qty":1,"unit_cost":85,"total":85},
    {"item":"UV sterilizer (254nm, 40 mJ/cm2)","qty":1,"unit_cost":120,"total":120},
    {"item":"Centrifugal pump (VFD, 250W)","qty":1,"unit_cost":95,"total":95},
    {"item":"Induction heater (1.8kW, 240V)","qty":1,"unit_cost":150,"total":150},
    {"item":"Induction coil (copper, 42-turn)","qty":1,"unit_cost":35,"total":35},
    {"item":"Solenoid valves (x5)","qty":5,"unit_cost":18,"total":90},
    {"item":"Sensors (level/turb/cond/temp/flow/psi)","qty":6,"unit_cost":25,"total":150},
    {"item":"Control panel (touch, WiFi)","qty":1,"unit_cost":75,"total":75},
    {"item":"Piping (3/4\" insulated, SS)","qty":1,"unit_cost":45,"total":45},
    {"item":"Backflow preventer","qty":1,"unit_cost":28,"total":28},
    {"item":"Heat exchanger (counter-flow)","qty":1,"unit_cost":65,"total":65},
    {"item":"Misc fittings, wiring, seals","qty":1,"unit_cost":52,"total":52},
]

# --- Bill of Materials (public house, 12-stall) ---
BOM_HOUSE = [
    {"item":"Building shell (18x12m, epoxy floor)","qty":1,"unit_cost":85000,"total":85000},
    {"item":"Stall partitions (SS 304, 12 stalls)","qty":12,"unit_cost":450,"total":5400},
    {"item":"Vandal-proof showerheads","qty":12,"unit_cost":65,"total":780},
    {"item":"Central eq tank (1500 gal, SS 316L)","qty":1,"unit_cost":4200,"total":4200},
    {"item":"Treatment skid (modular, 5-stage)","qty":1,"unit_cost":18000,"total":18000},
    {"item":"Pre-filter cartridges (50um)","qty":4,"unit_cost":8,"total":32},
    {"item":"Carbon cartridges","qty":4,"unit_cost":22,"total":88},
    {"item":"Microfilter cartridges (0.1um)","qty":4,"unit_cost":45,"total":180},
    {"item":"Ultrafilter membranes (0.02um)","qty":4,"unit_cost":85,"total":340},
    {"item":"UV sterilizers (industrial)","qty":2,"unit_cost":280,"total":560},
    {"item":"Centrifugal pumps (VFD, 1.5kW)","qty":3,"unit_cost":380,"total":1140},
    {"item":"Induction heaters (3kW, central)","qty":2,"unit_cost":320,"total":640},
    {"item":"Distribution manifold (3\" SS)","qty":1,"unit_cost":1200,"total":1200},
    {"item":"Risers + valves (per stall)","qty":12,"unit_cost":85,"total":1020},
    {"item":"Sensor suite (per stall + central)","qty":18,"unit_cost":30,"total":540},
    {"item":"Control system (PLC + SCADA)","qty":1,"unit_cost":8500,"total":8500},
    {"item":"Heat exchangers (industrial)","qty":2,"unit_cost":450,"total":900},
    {"item":"Signage (purple pipe, non-potable)","qty":12,"unit_cost":12,"total":144},
    {"item":"Electrical (panels, GFCI, wiring)","qty":1,"unit_cost":4200,"total":4200},
    {"item":"Plumbing misc (fittings, insulation)","qty":1,"unit_cost":2800,"total":2800},
]

# Physics constants
GAL_TO_L = 3.78541
WATER_SH = 4.186  # kJ/(kg*C)

def F_TO_C(f): return (f-32.0)*5.0/9.0

def energy_to_heat_gal(gallons, t_in_f, t_out_f):
    liters = gallons * GAL_TO_L
    dt = F_TO_C(t_out_f) - F_TO_C(t_in_f)
    return (liters * 1.0 * WATER_SH * dt) / 3600.0  # kWh

COST = {"water_per_gal":0.004,"sewer_per_gal":0.005,"electricity_per_kwh":0.16}

RECIRC = {"water_recovery_frac":0.90,"heat_recovery_frac":0.85,
    "initial_fill_gal":1.5,"makeup_per_hour_gal":0.5,
    "filter_flush_gal":0.1,"backflush_interval_min":30}

CONVENTIONAL = {"flow_gpm":2.5,"avg_shower_min":8.0,"temp_f":102.0,"inlet_temp_f":55.0}

# Environmental impact constants
ENV = {
    "co2_per_kwh_kg": 0.42,       # kg CO2 per kWh (US grid average)
    "co2_per_gal_water_kg": 0.0015, # kg CO2 per gallon of municipal water (treatment+distribution)
    "co2_per_therm_kg": 5.3,       # kg CO2 per therm of natural gas
    "water_heater_gas_eff": 0.80,  # gas water heater efficiency
    "gas_per_gal_heated_therm": 0.0045, # therms to heat 1 gal from 55F to 102F at 80% eff
}

# ROI / Payback
ROI = {
    "stall_unit_cost": sum(i["total"] for i in BOM_STALL),  # $1,730
    "house_total_cost": sum(i["total"] for i in BOM_HOUSE),  # $135,664
    "stall_install_cost": 400,     # installation labor
    "house_install_cost": 25000,   # building fitout
    "stall_filter_annual": 8*12 + 22*4 + 45*2 + 85*2 + 35,  # annual filter replacement cost
    "house_filter_annual": (8*12 + 22*4 + 45*2 + 85*2 + 35) * 4,  # 4x scale
    "stall_elec_annual": 250,      # estimated annual electricity for pump+heater+UV
    "house_elec_annual": 3500,     # estimated annual electricity
    "maintenance_annual_stall": 100,
    "maintenance_annual_house": 2000,
}

# Display scales
STALL_DISP = 1.0/800.0; TUB_DISP = 1.0/1000.0; HOUSE_DISP = 1.0/12000.0

# Colors
BG_TOP=(8,14,24); BG_BOT=(2,4,8); C_PANEL=(16,22,32); C_PANEL_HI=(28,38,54)
C_TEXT=(224,230,238); C_TEXT_DIM=(150,160,175); C_ACCENT=(90,200,255)
C_GOOD=(90,220,130); C_WARN=(255,200,60); C_BAD=(255,90,90)
C_WATER=(40,120,200); C_WATER_HOT=(220,80,50); C_FRESH=(60,180,220)
C_RECYCLED=(140,80,180); C_DRAIN=(80,80,90); C_TANK=(150,158,168)
C_PIPE=(180,185,195); C_PIPE_INSUL=(200,180,120); C_FILTER=(70,130,100)
C_PUMP=(120,100,80); C_HEATER=(200,80,40); C_COIL=(180,130,50)
C_UV=(130,80,220); C_UV_GLOW=(180,120,255); C_GLASS=(120,180,200)
C_FLOOR=(70,75,85); C_DRAIN_GRATE=(100,105,115); C_SHOWERHEAD=(160,165,175)
C_BUILDING=(80,85,95); C_STALL_WALL=(100,105,115); C_SKYLIGHT=(150,200,230)
C_SIGN=(180,120,200); C_FLOOR_EP=(60,65,75); C_FLOW_ARROW=(90,220,255)
C_METAL=(170,175,185); C_METAL_DARK=(90,95,105); C_TILE=(200,200,210); C_TILE_GROUT=(140,140,150)
C_GROUND=(45,50,40); C_GRASS=(50,80,45); C_ROOF=(70,45,40); C_DOOR=(90,60,35)
C_LED_ON=(90,220,130); C_LED_OFF=(40,60,45); C_RUBBER=(35,35,40); C_CHROME=(200,205,215)
C_WATER_DEEP=(20,60,120); C_TILE_FLOOR=(180,185,195); C_TILE_DARK=(150,155,165)

# === SECTION 2: MINI 3D ENGINE ===

def rot_x(a):
    c,s=math.cos(a),math.sin(a); return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def rot_y(a):
    c,s=math.cos(a),math.sin(a); return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def rot_z(a):
    c,s=math.cos(a),math.sin(a); return np.array([[c,-s,0],[s,c,0],[0,0,1]])

class Mesh:
    def __init__(self,verts,faces,color,name="",spin=0.0,pivot=(0,0,0),tilt=(0,0)):
        self.verts=verts; self.faces=faces
        self.color=color; self.name=name; self.spin=spin
        self.pivot=pivot; self.tilt=tilt

def _box(cx,cy,cz,sx,sy,sz):
    hx,hy,hz=sx/2,sy/2,sz/2
    v=[(cx-hx,cy-hy,cz-hz),(cx+hx,cy-hy,cz-hz),(cx+hx,cy+hy,cz-hz),(cx-hx,cy+hy,cz-hz),
       (cx-hx,cy-hy,cz+hz),(cx+hx,cy-hy,cz+hz),(cx+hx,cy+hy,cz+hz),(cx-hx,cy+hy,cz+hz)]
    f=[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
    return v,f

def _cylinder(r,z0,z1,seg=28):
    verts,faces=[],[]; ang=np.linspace(0,2*np.pi,seg,endpoint=False)
    for z in (z0,z1):
        for a in ang: verts.append((r*math.cos(a),r*math.sin(a),z))
    for i in range(seg):
        a,b=i,(i+1)%seg; faces.append((a,b,seg+b,seg+a))
    return verts,faces

def _solid_cylinder(r,z0,z1,seg=28):
    verts,faces=_cylinder(r,z0,z1,seg)
    c0=len(verts); verts.append((0,0,z0)); c1=len(verts); verts.append((0,0,z1))
    for i in range(seg):
        a,b=i,(i+1)%seg; faces.append((c0,b,a)); faces.append((c1,seg+a,seg+b))
    return verts,faces

def _pipe(p0,p1,r,seg=10):
    p0=np.asarray(p0,float); p1=np.asarray(p1,float)
    axis=p1-p0; length=np.linalg.norm(axis)
    if length<1e-9: return [],[]
    axis=axis/length
    up=np.array([0,0,1.0]) if abs(axis[2])<0.9 else np.array([1.0,0,0])
    u=np.cross(axis,up); u=u/np.linalg.norm(u); v=np.cross(axis,u)
    verts,faces=[],[]; ang=np.linspace(0,2*np.pi,seg,endpoint=False)
    for t in (0.0,1.0):
        center=p0+axis*length*t
        for a in ang:
            verts.append(tuple(center+r*(math.cos(a)*u+math.sin(a)*v)))
    for i in range(seg):
        a,b=i,(i+1)%seg; faces.append((a,b,seg+b,seg+a))
    return verts,faces

def _torus(r_maj,r_min,seg_maj=20,seg_minor=8):
    verts,faces=[],[]
    for i in range(seg_maj):
        a=2*np.pi*i/seg_maj
        for j in range(seg_minor):
            b=2*np.pi*j/seg_minor
            verts.append(((r_maj+r_min*math.cos(b))*math.cos(a),
                (r_maj+r_min*math.cos(b))*math.sin(a),r_min*math.sin(b)))
    for i in range(seg_maj):
        for j in range(seg_minor):
            i2=(i+1)%seg_maj; j2=(j+1)%seg_minor
            faces.append((i*seg_minor+j,i*seg_minor+j2,i2*seg_minor+j2,i2*seg_minor+j))
    return verts,faces

def _cone(r_bot,r_top,z0,z1,seg=20):
    verts,faces=[],[]; ang=np.linspace(0,2*np.pi,seg,endpoint=False)
    for z,r in ((z0,r_bot),(z1,r_top)):
        for a in ang: verts.append((r*math.cos(a),r*math.sin(a),z))
    for i in range(seg):
        a,b=i,(i+1)%seg; faces.append((a,b,seg+b,seg+a))
    return verts,faces

def _sphere(cx,cy,cz,r,seg=12):
    verts,faces=[],[]
    for i in range(seg+1):
        phi=math.pi*i/seg
        for j in range(seg):
            theta=2*math.pi*j/seg
            verts.append((cx+r*math.sin(phi)*math.cos(theta),
                          cy+r*math.sin(phi)*math.sin(theta),
                          cz+r*math.cos(phi)))
    for i in range(seg):
        for j in range(seg):
            a=i*seg+j; b=i*seg+(j+1)%seg; c=(i+1)*seg+j; d=(i+1)*seg+(j+1)%seg
            if i>0: faces.append((a,b,d,c))
    return verts,faces

def _dome(cx,cy,cz,r,seg=12):
    verts,faces=[],[]
    for i in range(seg//2+1):
        phi=math.pi*i/seg
        for j in range(seg):
            theta=2*math.pi*j/seg
            verts.append((cx+r*math.sin(phi)*math.cos(theta),
                          cy+r*math.sin(phi)*math.sin(theta),
                          cz+r*math.cos(phi)))
    for i in range(seg//2):
        for j in range(seg):
            a=i*seg+j; b=i*seg+(j+1)%seg; c=(i+1)*seg+j; d=(i+1)*seg+(j+1)%seg
            faces.append((a,b,d,c))
    return verts,faces

def _grid_plane(cx,cy,cz,w,d,tiles_x,tiles_y):
    verts,faces=[],[]
    tw=w/tiles_x; td=d/tiles_y
    for i in range(tiles_x):
        for j in range(tiles_y):
            x0=cx-w/2+i*tw; x1=x0+tw; y0=cy-d/2+j*td; y1=y0+td
            base=len(verts)
            verts.extend([(x0,y0,cz),(x1,y0,cz),(x1,y1,cz),(x0,y1,cz)])
            col=C_TILE_FLOOR if (i+j)%2==0 else C_TILE_DARK
            faces.append((base,base+1,base+2,base+3))
    return verts,faces

class Camera:
    def __init__(self):
        self.azimuth=0.5; self.elevation=0.3; self.distance=3.5
        self.pan_x=0.0; self.pan_y=0.0; self.fov=60.0
    def project(self,verts,w,h):
        ca,sa=math.cos(self.azimuth),math.sin(self.azimuth)
        ce,se=math.cos(self.elevation),math.sin(self.elevation)
        ry=np.array([[ca,0,sa],[0,1,0],[-sa,0,ca]])
        rx=np.array([[1,0,0],[0,ce,-se],[0,se,ce]])
        vs=np.asarray(verts,dtype=float).copy()
        vs[:,[1,2]]=vs[:,[2,1]]
        v=vs@ry.T@rx.T; v[:,2]+=self.distance
        f=(h/2)/math.tan(math.radians(self.fov/2))
        mask=v[:,2]>0.01; sx=np.zeros(len(v)); sy=np.zeros(len(v))
        sx[mask]=w/2+(v[mask,0]/v[mask,2])*f+self.pan_x
        sy[mask]=h/2-(v[mask,1]/v[mask,2])*f+self.pan_y
        return np.column_stack([sx,sy]),v[:,2],mask
    def orbit(self,dx,dy):
        self.azimuth-=dx*0.005; self.elevation=max(-1.4,min(1.4,self.elevation+dy*0.005))
    def zoom(self,dz): self.distance=max(1.0,min(20.0,self.distance*(1.0+dz*0.1)))
    def pan(self,dx,dy): self.pan_x+=dx; self.pan_y+=dy

def _shade_color(color, factor):
    """Multiply RGB by factor, clamped to 0-255."""
    return (max(0, min(255, int(color[0]*factor))),
            max(0, min(255, int(color[1]*factor))),
            max(0, min(255, int(color[2]*factor))))

# Light directions (normalized) — key + fill for two-light setup
LIGHT_DIR = np.array([-0.4, 0.6, -0.7])
LIGHT_DIR = LIGHT_DIR / np.linalg.norm(LIGHT_DIR)
FILL_DIR = np.array([0.5, -0.3, 0.6])
FILL_DIR = FILL_DIR / np.linalg.norm(FILL_DIR)
AMBIENT = 0.30  # ambient light fraction
SPECULAR_STRENGTH = 0.25  # specular highlight intensity

def render_meshes(screen,meshes,angle,cam,w,h,show_labels=False,font=None):
    polys=[]
    ca,sa=math.cos(cam.azimuth),math.sin(cam.azimuth)
    ce,se=math.cos(cam.elevation),math.sin(cam.elevation)
    f=(h/2)/math.tan(math.radians(cam.fov/2))
    hw,hh2,pnx,pny,dist=w/2.0,h/2.0,cam.pan_x,cam.pan_y,cam.distance
    ldx,ldy,ldz=LIGHT_DIR[0],LIGHT_DIR[2],LIGHT_DIR[1]
    fdx,fdy,fdz=FILL_DIR[0],FILL_DIR[2],FILL_DIR[1]
    for mesh in meshes:
        spin=mesh.spin; tilt=mesh.tilt
        pvx,pvy,pvz=mesh.pivot[0],mesh.pivot[1],mesh.pivot[2]
        mverts=[(v[0],v[1],v[2]) for v in mesh.verts]
        if spin:
            cs,ss=math.cos(angle*spin),math.sin(angle*spin)
            if tilt[0] or tilt[1]:
                rx,ry=tilt; crx,srx=math.cos(rx),math.sin(rx); cry,sry=math.cos(ry),math.sin(ry)
                wv=[]
                for x,y,z in mverts:
                    x2=cs*x-ss*y; y2=ss*x+cs*y; z2=z
                    x3=x2*cry+z2*sry; z3=-x2*sry+z2*cry
                    y4=y2*crx-z3*srx; z4=y2*srx+z3*crx
                    wv.append((x3+pvx,y4+pvy,z4+pvz))
            else:
                wv=[(cs*x-ss*y+pvx,ss*x+cs*y+pvy,z+pvz) for x,y,z in mverts]
        elif tilt[0] or tilt[1]:
            rx,ry=tilt; crx,srx=math.cos(rx),math.sin(rx); cry,sry=math.cos(ry),math.sin(ry)
            wv=[]
            for x,y,z in mverts:
                x2=x*cry+z*sry; z2=-x*sry+z*cry
                y3=y*crx-z2*srx; z3=y*srx+z2*crx
                wv.append((x2+pvx,y3+pvy,z3+pvz))
        else:
            wv=[(x+pvx,y+pvy,z+pvz) for x,y,z in mverts]
        wv=[(x,z,y) for x,y,z in wv]
        nv=len(wv)
        sp_x=[0.0]*nv; sp_y=[0.0]*nv; depth=[0.0]*nv; vmask=[False]*nv
        for i in range(nv):
            x,y,z=wv[i]
            x2=ca*x+sa*z; z2=-sa*x+ca*z
            y3=ce*y-se*z2; z3=se*y+ce*z2+dist
            depth[i]=z3
            if z3>0.01:
                vmask[i]=True
                inv=1.0/z3
                sp_x[i]=hw+x2*inv*f+pnx
                sp_y[i]=hh2-y3*inv*f+pny
        mc=mesh.color; mf=mesh.faces; mn=mesh.name
        for face in mf:
            idx=list(face)
            if not all(vmask[i] for i in idx): continue
            ni=len(idx)
            avg_z=sum(depth[i] for i in idx)/ni
            pts=[(sp_x[i],sp_y[i]) for i in idx]
            if ni>=3:
                area=(pts[1][0]-pts[0][0])*(pts[2][1]-pts[0][1])-(pts[1][1]-pts[0][1])*(pts[2][0]-pts[0][0])
                if area>0: continue
            if ni>=3:
                v0=wv[idx[0]]; v1=wv[idx[1]]; v2=wv[idx[2]]
                ax=v1[0]-v0[0]; ay=v1[1]-v0[1]; az=v1[2]-v0[2]
                bx=v2[0]-v0[0]; by=v2[1]-v0[1]; bz=v2[2]-v0[2]
                nx=ay*bz-az*by; ny=az*bx-ax*bz; nz=ax*by-ay*bx
                nl2=nx*nx+ny*ny+nz*nz
                if nl2>1e-18:
                    inv=1.0/math.sqrt(nl2)
                    nx*=inv; ny*=inv; nz*=inv
                    # Key light (Lambertian)
                    dk=-(nx*ldx+ny*ldy+nz*ldz)
                    if dk<0.0: dk=0.0
                    # Fill light (softer, from opposite side)
                    df=-(nx*fdx+ny*fdy+nz*fdz)
                    if df<0.0: df=0.0
                    df*=0.35
                    # Specular (Blinn-Phong half-vector approximation)
                    hx=ldx; hy=ldy; hz=ldz  # view dir is +Z in camera space
                    dh=-(nx*hx+ny*hy+nz*hz)
                    if dh>0.0:
                        spec=dh**16*SPECULAR_STRENGTH
                    else:
                        spec=0.0
                    lf=AMBIENT+(1.0-AMBIENT)*dk+df+spec
                else:
                    lf=AMBIENT
            else:
                lf=AMBIENT
            # Atmospheric perspective: blend towards bg color with distance
            fog=1.0-min(0.35,max(0.0,(avg_z-2.0)*0.04))
            lf*=fog
            # Atmospheric tint: far objects get slightly bluer/darker
            atmo=(1.0-fog)*0.3
            r_val=max(0,min(255,int(mc[0]*lf+atmo*BG_TOP[0])))
            g_val=max(0,min(255,int(mc[1]*lf+atmo*BG_TOP[1])))
            b_val=max(0,min(255,int(mc[2]*lf+atmo*BG_TOP[2])))
            shaded=(r_val,g_val,b_val)
            polys.append((avg_z,pts,shaded,mn,mc))
    polys.sort(key=lambda p:-p[0])
    for z,pts,color,label,orig_color in polys:
        try:
            pygame.draw.polygon(screen,color,pts)
            if len(pts)>=3:
                # Calculate screen-space area for edge LOD
                area=abs((pts[1][0]-pts[0][0])*(pts[2][1]-pts[0][1])-
                         (pts[1][1]-pts[0][1])*(pts[2][0]-pts[0][0]))
                if area>8:
                    # Edge brightness scales with area (bigger faces = more visible edges)
                    edge_factor=0.25+min(0.2,area*0.001)
                    edge=(max(0,min(255,int(orig_color[0]*edge_factor))),
                          max(0,min(255,int(orig_color[1]*edge_factor))),
                          max(0,min(255,int(orig_color[2]*edge_factor))))
                    pygame.draw.aalines(screen,edge,True,pts)
        except: pass
    if show_labels and font:
        for z,pts,color,label,orig_color in polys:
            if label and len(pts)>=3:
                cx=sum(p[0] for p in pts)/len(pts); cy=sum(p[1] for p in pts)/len(pts)
                if 0<cx<w and 0<cy<h:
                    screen.blit(font.render(label,True,C_TEXT),(cx+8,cy-8))

def draw_3d_dimensions(screen,cam,w,h,font_sm,mode_name):
    """Draw dimension annotations (leader lines + measurements) in 3D view."""
    if mode_name=="STALL":
        dims=[
            ((-STALL["pan_w_mm"]/2,0,0),(STALL["pan_w_mm"]/2,0,0),f"{STALL['pan_w_mm']}mm"),
            ((0,-STALL["pan_d_mm"]/2,0),(0,STALL["pan_d_mm"]/2,0),f"{STALL['pan_d_mm']}mm"),
            ((0,0,0),(0,0,STALL["stall_h_mm"]),f"{STALL['stall_h_mm']}mm"),
        ]
        scale=STALL_DISP
    elif mode_name=="TUB":
        dims=[
            ((-TUB["tub_w_mm"]/2,0,0),(TUB["tub_w_mm"]/2,0,0),f"{TUB['tub_w_mm']}mm"),
            ((0,0,0),(0,0,TUB["tub_h_mm"]),f"{TUB['tub_h_mm']}mm"),
        ]
        scale=TUB_DISP
    elif mode_name=="HOUSE":
        dims=[
            ((-HOUSE["building_w_mm"]/2,0,0),(HOUSE["building_w_mm"]/2,0,0),f"{HOUSE['building_w_mm']}mm"),
            ((0,-HOUSE["building_d_mm"]/2,0),(0,HOUSE["building_d_mm"]/2,0),f"{HOUSE['building_d_mm']}mm"),
            ((0,0,0),(0,0,HOUSE["building_h_mm"]),f"{HOUSE['building_h_mm']}mm"),
        ]
        scale=HOUSE_DISP
    else:
        return

    for p1,p2,label in dims:
        v=np.array([p1,p2])*scale
        sp,depth,mask=cam.project(v,w,h)
        if all(mask):
            x1,y1=sp[0]; x2,y2=sp[1]
            # Extension lines
            pygame.draw.line(screen,C_WARN,(x1,y1),(x1,y1-15),1)
            pygame.draw.line(screen,C_WARN,(x2,y2),(x2,y2-15),1)
            # Dimension line
            pygame.draw.line(screen,C_WARN,(x1,y1-12),(x2,y2-12),1)
            # Arrowheads
            dx=x2-x1; dy=y2-y1; d=max(1,(dx**2+dy**2)**0.5)
            pygame.draw.polygon(screen,C_WARN,[(x1,y1-12),(x1+5*dx/d,y1-12+5*dy/d),(x1+5*dx/d,y1-12-5*dy/d)])
            pygame.draw.polygon(screen,C_WARN,[(x2,y2-12),(x2-5*dx/d,y2-12+5*dy/d),(x2-5*dx/d,y2-12-5*dy/d)])
            # Label
            mx,my=(x1+x2)/2,(y1+y2)/2-12
            screen.blit(font_sm.render(label,True,C_WARN),(mx-20,my-14))

def draw_water_particles(screen,cam,w,h,angle,mode_name):
    """Render animated water spray particles falling from showerhead in 3D."""
    if mode_name=="STALL":
        head_z=STALL["head_mount_h_mm"]*STALL_DISP
        head_r=STALL["head_d_mm"]*STALL_DISP*0.4
        pan_z=0; scale=STALL_DISP
        n_particles=40
    elif mode_name=="TUB":
        head_z=TUB["head_mount_h_mm"]*TUB_DISP
        head_r=TUB["head_d_mm"]*TUB_DISP*0.4
        pan_z=TUB["tub_h_mm"]*TUB_DISP*0.5; scale=TUB_DISP
        n_particles=30
    elif mode_name=="HOUSE":
        sh=HOUSE["stall_h_mm"]*HOUSE_DISP
        head_z=sh*0.85; head_r=15*HOUSE_DISP*0.4
        pan_z=0; scale=HOUSE_DISP
        n_particles=15
    else:
        return

    ca,sa=math.cos(cam.azimuth),math.sin(cam.azimuth)
    ce,se=math.cos(cam.elevation),math.sin(cam.elevation)
    cf=(h/2)/math.tan(math.radians(cam.fov/2))
    hw,hh2,pnx,pny,cdist=w/2.0,h/2.0,cam.pan_x,cam.pan_y,cam.distance
    for i in range(n_particles):
        phase=(angle*1.5+i*0.137)%1.0
        a=2*math.pi*i*2.39996
        r=head_r*(0.2+0.8*phase)
        x=r*math.cos(a); y=r*math.sin(a)*0.3
        z=head_z-phase*(head_z-pan_z+0.02)
        alpha=1.0 if phase<0.85 else (1.0-(phase-0.85)/0.15)
        x2=ca*x+sa*y; zz=-sa*x+ca*y
        y3=ce*z-se*zz; z3=se*z+ce*zz+cdist
        if z3>0.01:
            inv=1.0/z3
            sx=hw+x2*inv*cf+pnx; sy=hh2-y3*inv*cf+pny
            size=max(1,int(3*scale*1000*(1-phase*0.5)))
            # Outer particle (darker, larger)
            col_outer=(int(C_WATER[0]*alpha*0.6),int(C_WATER[1]*alpha*0.6),int(C_WATER[2]*alpha*0.6))
            try: pygame.draw.circle(screen,col_outer,(int(sx),int(sy)),size+1)
            except: pass
            # Main particle
            col=(int(C_WATER[0]*alpha),int(C_WATER[1]*alpha),int(C_WATER[2]*alpha))
            try: pygame.draw.circle(screen,col,(int(sx),int(sy)),size)
            except: pass
            # Bright highlight core
            if size>2:
                hl=(int(min(255,C_WATER[0]*alpha+80)),int(min(255,C_WATER[1]*alpha+80)),int(min(255,C_WATER[2]*alpha+60)))
                try: pygame.draw.circle(screen,hl,(int(sx),int(sy)),max(1,size-2))
                except: pass


# === SECTION 3: GEOMETRY BUILDERS ===

def build_stall(angle,csm=None):
    meshes=[]; s=STALL_DISP
    # Ground plane
    v,f=_box(0,0,-30*s,3000*s,2500*s,5*s)
    meshes.append(Mesh(v,f,C_GROUND,""))
    # Tile floor pattern
    v,f=_grid_plane(0,0,2*s,STALL["pan_w_mm"]*s,STALL["pan_d_mm"]*s,4,4)
    meshes.append(Mesh(v,f,C_TILE_FLOOR,"Shower Floor"))
    # Pan base
    v,f=_box(0,0,0,STALL["pan_w_mm"]*s,STALL["pan_d_mm"]*s,20*s)
    meshes.append(Mesh(v,f,C_FLOOR,"Shower Pan"))
    # Curb edge
    v,f=_box(0,-STALL["pan_d_mm"]*s/2,15*s,STALL["pan_w_mm"]*s+20*s,20*s,30*s)
    meshes.append(Mesh(v,f,C_TILE_DARK,"Curb"))
    # Drain grate with detail
    v,f=_solid_cylinder(55*s,110*s,125*s,20)
    meshes.append(Mesh(v,f,C_DRAIN_GRATE,"Drain Grate"))
    v,f=_solid_cylinder(35*s,125*s,130*s,12)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Drain Inner"))
    # Glass enclosure (3 walls) with frame
    t=10*s; pw=STALL["pan_w_mm"]*s; pd=STALL["pan_d_mm"]*s; ph=STALL["stall_h_mm"]*s
    # Glass panels
    v,f=_box(0,pd/2,ph/2,pw,t,ph); meshes.append(Mesh(v,f,C_GLASS,"Glass Back"))
    v,f=_box(-pw/2,0,ph/2,t,pd,ph); meshes.append(Mesh(v,f,C_GLASS,"Glass Left"))
    v,f=_box(pw/2,0,ph/2,t,pd,ph); meshes.append(Mesh(v,f,C_GLASS,"Glass Right"))
    # Metal frames for glass
    ft=14*s
    v,f=_box(0,pd/2,ph/2,pw+ft,ft,ph+ft); meshes.append(Mesh(v,f,C_CHROME,"Back Frame"))
    v,f=_box(-pw/2,0,ph/2,ft,pd+ft,ph+ft); meshes.append(Mesh(v,f,C_CHROME,"Left Frame"))
    v,f=_box(pw/2,0,ph/2,ft,pd+ft,ph+ft); meshes.append(Mesh(v,f,C_CHROME,"Right Frame"))
    # Top rail
    v,f=_box(0,pd/2,ph,pw+ft,ft,ft); meshes.append(Mesh(v,f,C_CHROME,"Top Rail"))
    v,f=_box(-pw/2,0,ph,ft,pd+ft,ft); meshes.append(Mesh(v,f,C_CHROME,""))
    v,f=_box(pw/2,0,ph,ft,pd+ft,ft); meshes.append(Mesh(v,f,C_CHROME,""))
    # Door handle
    v,f=_box(pw/2-5*s,pd*0.1,ph*0.5,8*s,30*s,8*s)
    meshes.append(Mesh(v,f,C_CHROME,"Handle"))
    # Showerhead with detail
    hd=STALL["head_d_mm"]*s; hm=STALL["head_mount_h_mm"]*s; hh=STALL["head_h_mm"]*s
    # Mounting plate
    v,f=_box(0,pd/2-30*s,hm+hh+10*s,60*s,15*s,8*s)
    meshes.append(Mesh(v,f,C_CHROME,"Mount Plate"))
    # Arm
    v,f=_pipe((0,pd/2-50*s,hm+hh+5*s),(0,0,hm+hh+5*s),8*s,8); meshes.append(Mesh(v,f,C_CHROME,"Shower Arm"))
    # Head body (cone)
    v,f=_cone(hd/2,hd/3,hm,hm+hh,20); meshes.append(Mesh(v,f,C_CHROME,"Showerhead"))
    # Nozzle plate (sphere for detail)
    v,f=_sphere(0,0,hm-5*s,hd*0.35,10)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Nozzle"))
    # Water spray
    for i in range(STALL["spray_holes"]):
        a=2*math.pi*i/STALL["spray_holes"]
        r=hd*0.35*(0.5+0.5*((angle*2+i)%1.0))
        z=hm-abs(math.sin(angle*3+i*0.5))*(hm-120*s)
        v,f=_box(r*math.cos(a),r*math.sin(a)*0.3,z,6*s,6*s,6*s)
        meshes.append(Mesh(v,f,C_WATER,""))
    # Buffer tank under pan
    tw=STALL["tank_w_mm"]*s; td=STALL["tank_d_mm"]*s; th=STALL["tank_h_mm"]*s
    v,f=_box(0,0,-th/2,tw,td,th); meshes.append(Mesh(v,f,C_TANK,"Buffer Tank"))
    # Tank end caps
    v,f=_solid_cylinder(tw/2*0.98,0,8*s,16)
    meshes.append(Mesh(v,f,C_METAL,"Tank Cap Top"))
    v,f=_solid_cylinder(tw/2*0.98,-th,-th+8*s,16)
    meshes.append(Mesh(v,f,C_METAL,"Tank Cap Bottom"))
    # Water level with ripple
    wl=th*0.6*(0.5+0.1*math.sin(angle*2))
    v,f=_box(0,0,-th+wl/2,tw*0.85,td*0.85,wl); meshes.append(Mesh(v,f,C_RECYCLED,"Recycled Water"))
    # Water surface ripple
    ripple_z=-th+wl+1*s
    v,f=_box(0,0,ripple_z,tw*0.82,td*0.82,2*s)
    meshes.append(Mesh(v,f,C_WATER,""))
    # === Equipment outside the shower enclosure (to the right) ===
    # Right wall is at x=pw/2. Place equipment beyond it.
    equip_x=pw/2+80*s  # start 80mm beyond right wall
    # === REVERSE-FLOW BACKWASH FILTER TUBE ===
    ft_od=FILTRATION["tube_od_mm"]*s; ft_h=FILTRATION["tube_h_mm"]*s
    filt_x=equip_x+ft_od/2
    is_backwash = csm is not None and csm.state=="BACKFLUSH"
    # Outer tube housing
    v,f=_cylinder(ft_od/2,0,ft_h,24); meshes.append(Mesh(v,f,C_FILTER,"Filter Tube",pivot=(filt_x,0,0)))
    # End caps (top and bottom)
    v,f=_solid_cylinder(ft_od/2*1.05,-5*s,5*s,20)
    meshes.append(Mesh(v,f,C_METAL,"Filter Cap Bot",pivot=(filt_x,0,0)))
    v,f=_solid_cylinder(ft_od/2*1.05,ft_h-5*s,ft_h+5*s,20)
    meshes.append(Mesh(v,f,C_METAL,"Filter Cap Top",pivot=(filt_x,0,0)))
    # Internal SS 316L mesh cartridge (5 layers with decreasing pore size)
    mesh_od=FILTRATION["mesh_cartridge_od_mm"]*s; mesh_id=FILTRATION["mesh_cartridge_id_mm"]*s
    mesh_h=ft_h*0.85; mesh_z0=ft_h*0.075
    # Cartridge center tube (perforated core)
    v,f=_cylinder(mesh_id/2,mesh_z0,mesh_z0+mesh_h,16)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Cartridge Core",pivot=(filt_x,0,0)))
    # 5 mesh layers (concentric cylinders with different colors)
    mesh_cols=[(180,180,180),(160,160,170),(140,150,160),(120,140,150),(100,130,140)]
    for mi in range(FILTRATION["mesh_layers"]):
        layer_od=mesh_od-(mi*mesh_od*0.15/FILTRATION["mesh_layers"])
        v,f=_cylinder(layer_od/2,mesh_z0+mi*mesh_h/5,mesh_z0+(mi+1)*mesh_h/5,16)
        meshes.append(Mesh(v,f,mesh_cols[mi],f"Mesh {FILTRATION['mesh_pore_sizes_um'][mi]}um",pivot=(filt_x,0,0)))
    # Stage band rings (external markers)
    stage_h=ft_h/5; cols=[C_FILTER,(100,80,50),(80,120,100),(60,100,140),C_UV]
    names=["Pre 50um","Carbon","Micro 0.1um","Ultra 0.02um","UV"]
    for i in range(5):
        v,f=_cylinder(ft_od/2*0.82,i*stage_h-1*s,i*stage_h+1*s,20)
        meshes.append(Mesh(v,f,C_METAL_DARK,"",pivot=(filt_x,0,0)))
    # UV glow at top stage
    glow=0.5+0.5*math.sin(angle*4)
    uv_col=tuple(int(c*glow*0.6+40) for c in C_UV_GLOW)
    v,f=_solid_cylinder(ft_od/2*0.5,ft_h-20*s,ft_h,16)
    meshes.append(Mesh(v,f,uv_col,"UV Glow",pivot=(filt_x,0,0)))
    # Backwash ports: top inlet (for reverse flow) and bottom drain
    bw_port_r=10*s
    # Top backwash inlet port (side port at top)
    v,f=_box(filt_x+ft_od/2-5*s,0,ft_h-30*s,20*s,bw_port_r*2,15*s)
    meshes.append(Mesh(v,f,C_METAL,"BW Inlet Port",pivot=(filt_x,0,0)))
    # Bottom backwash drain port (side port at bottom)
    v,f=_box(filt_x+ft_od/2-5*s,0,15*s,20*s,bw_port_r*2,15*s)
    meshes.append(Mesh(v,f,C_METAL,"BW Drain Port",pivot=(filt_x,0,0)))
    # Chemical wash reservoir (small tank mounted on side)
    chem_w=30*s; chem_h=40*s; chem_d=25*s
    v,f=_box(filt_x+ft_od/2+chem_w/2+10*s,0,ft_h*0.5,chem_w,chem_d,chem_h)
    meshes.append(Mesh(v,f,C_WARN,"Chem Wash Reservoir",pivot=(filt_x,0,0)))
    # Chemical wash feed tube
    v,f=_pipe((filt_x+ft_od/2+10*s,0,ft_h*0.5),(filt_x+ft_od/2-2*s,0,ft_h-25*s),3*s)
    meshes.append(Mesh(v,f,C_WARN,"Chem Feed",pivot=(filt_x,0,0)))
    # 3-way reversing valve at top (SV-BW1)
    v,f=_box(filt_x,0,ft_h+15*s,35*s,35*s,25*s)
    meshes.append(Mesh(v,f,C_WARN,"3-Way Valve BW1",pivot=(filt_x,0,0)))
    # 3-way reversing valve at bottom (SV-BW2)
    v,f=_box(filt_x,0,-15*s,35*s,35*s,25*s)
    meshes.append(Mesh(v,f,C_WARN,"3-Way Valve BW2",pivot=(filt_x,0,0)))
    # Backwash drain pipe to sewer
    v,f=_pipe((filt_x,0,-15*s),(filt_x+80*s,0,-th*0.9),6*s)
    meshes.append(Mesh(v,f,C_DRAIN,"BW Drain Pipe",pivot=(filt_x,0,0)))
    # Pump with base plate
    pd_p=PUMP["d_mm"]*s; ph_p=PUMP["h_mm"]*s
    pump_x=filt_x+ft_od/2+60*s+pd_p/2
    v,f=_box(pump_x,0,-2*s,pd_p*1.4,pd_p*1.4,4*s)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Pump Base"))
    v,f=_solid_cylinder(pd_p/2,0,ph_p,20)
    meshes.append(Mesh(v,f,C_PUMP,"Pump",spin=2.0,pivot=(pump_x,0,ph_p/2)))
    # Pump housing ring
    v,f=_cylinder(pd_p/2*1.1,ph_p*0.3,ph_p*0.4,16)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(pump_x,0,ph_p/2)))
    # Induction heater with base
    hp_d=HEATER["pipe_d_mm"]*s; hp_h=HEATER["pipe_h_mm"]*s; coil_d=HEATER["coil_d_mm"]*s
    heat_x=pump_x+pd_p/2+60*s+hp_d/2
    v,f=_box(heat_x,0,-2*s,hp_d*1.5,hp_d*1.5,4*s)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Heater Base"))
    v,f=_cylinder(hp_d/2,0,hp_h,16); meshes.append(Mesh(v,f,C_HEATER,"Induction Pipe",pivot=(heat_x,0,0)))
    # End caps
    v,f=_solid_cylinder(hp_d/2*1.1,-3*s,3*s,12)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(heat_x,0,0)))
    v,f=_solid_cylinder(hp_d/2*1.1,hp_h-3*s,hp_h+3*s,12)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(heat_x,0,0)))
    for ci in range(8):
        v,f=_torus(coil_d/2,4*s,10,4)
        meshes.append(Mesh(v,f,C_COIL,"",pivot=(heat_x,0,(ci+0.5)*hp_h/8)))
    # Pipes with chrome fittings — routed outside the shower
    # Drain: from center of pan down to buffer tank
    v,f=_pipe((0,0,-th*0.3),(0,0,0),6*s); meshes.append(Mesh(v,f,C_PIPE,"Drain Pipe"))
    # Buffer tank -> Filter (under floor, then up beside shower)
    v,f=_pipe((tw*0.4,0,-th*0.3),(filt_x,0,-10*s),6*s); meshes.append(Mesh(v,f,C_PIPE,"Tank->Filter"))
    v,f=_pipe((filt_x,0,-10*s),(filt_x,0,0),6*s); meshes.append(Mesh(v,f,C_PIPE,""))
    # Filter -> Pump
    v,f=_pipe((filt_x,0,ft_h*0.9),(pump_x,0,ph_p*0.7),6*s); meshes.append(Mesh(v,f,C_PIPE,"Filter->Pump"))
    # Pump -> Heater
    v,f=_pipe((pump_x,0,ph_p*0.5),(heat_x,0,hp_h*0.5),6*s); meshes.append(Mesh(v,f,C_PIPE,"Pump->Heater"))
    # Heater -> Showerhead (hot pipe, routed up and over the right wall)
    v,f=_pipe((heat_x,0,hp_h),(heat_x,0,hm+hh),8*s); meshes.append(Mesh(v,f,C_PIPE_INSUL,"Hot Pipe"))
    v,f=_pipe((heat_x,0,hm+hh),(0,0,hm+hh),8*s); meshes.append(Mesh(v,f,C_PIPE_INSUL,""))
    # Pipe insulation bands on hot pipe
    for bz in [hm*0.3,hm*0.6,hm*0.9]:
        v,f=_cylinder(9*s,bz-2*s,bz+2*s,10)
        meshes.append(Mesh(v,f,C_METAL_DARK,"",pivot=(heat_x,0,0)))
    # Fresh makeup — into buffer tank from outside
    v,f=_pipe((tw*0.5+50*s,td*0.4,-th*0.5),(tw*0.3,0,-th*0.3),4*s); meshes.append(Mesh(v,f,C_FRESH,"Fresh Makeup"))
    # Overflow — from buffer tank to sewer
    v,f=_pipe((-tw*0.5,-td*0.4,-th*0.8),(-tw*0.3-50*s,0,-th*0.9),4*s); meshes.append(Mesh(v,f,C_DRAIN,"Overflow"))
    # Heat exchanger — behind the shower (negative Y, behind back wall)
    hx_w=120*s; hx_d=60*s; hx_h=80*s; hx_x=-tw*0.3; hx_z=-th*0.5; hx_y=pd/2+80*s
    v,f=_box(hx_x,hx_y,hx_z,hx_w,hx_d,hx_h); meshes.append(Mesh(v,f,C_PIPE_INSUL,"Heat Exchanger"))
    # HX end plates
    v,f=_box(hx_x-hx_w/2,hx_y,hx_z,4*s,hx_d*1.1,hx_h*1.1)
    meshes.append(Mesh(v,f,C_METAL,""))
    v,f=_box(hx_x+hx_w/2,hx_y,hx_z,4*s,hx_d*1.1,hx_h*1.1)
    meshes.append(Mesh(v,f,C_METAL,""))
    for ti in range(4):
        ty=hx_y-hx_d*0.3+ti*hx_d*0.2
        v,f=_pipe((hx_x-hx_w*0.4,ty,hx_z),(hx_x+hx_w*0.4,ty,hx_z),3*s,8)
        col=C_WATER_HOT if ti<2 else C_FRESH
        meshes.append(Mesh(v,f,col,""))
    # HX pipes — drain to HX, HX to tank
    v,f=_pipe((-tw*0.3,0,-th*0.3),(hx_x+hx_w*0.4,hx_y-hx_d*0.3,hx_z),4*s); meshes.append(Mesh(v,f,C_DRAIN,"Drain->HX"))
    v,f=_pipe((hx_x-hx_w*0.4,hx_y+hx_d*0.3,hx_z),(tw*0.3,0,-th*0.3),4*s); meshes.append(Mesh(v,f,C_FRESH,"HX->Tank"))
    # Control panel — mounted on back wall inside shower
    cp_w=80*s; cp_h=120*s; cp_d=15*s; cp_x=pw*0.35; cp_y=pd/2-cp_d/2; cp_z=ph*0.45
    v,f=_box(cp_x,cp_y,cp_z,cp_w,cp_d,cp_h); meshes.append(Mesh(v,f,C_METAL_DARK,"Control Panel"))
    # Panel display
    v,f=_box(cp_x,cp_y-cp_d/2-1*s,cp_z,cp_w*0.7,cp_d*0.1,cp_h*0.25)
    glow_col=tuple(min(255,int(c+60)) for c in C_ACCENT)
    meshes.append(Mesh(v,f,glow_col,"Display"))
    # Panel buttons with LED
    for bi in range(3):
        bx=cp_x-cp_w*0.3+bi*cp_w*0.3
        v,f=_box(bx,cp_y-cp_d/2-1*s,cp_z-cp_h*0.3,10*s,2*s,10*s)
        led_col=C_LED_ON if bi==0 else (C_WARN if bi==1 else C_BAD)
        meshes.append(Mesh(v,f,led_col,""))
        # LED dot
        v,f=_sphere(bx,cp_y-cp_d/2-2*s,cp_z-cp_h*0.3,3*s,6)
        meshes.append(Mesh(v,f,led_col,""))
    # Sensor mounts with LED — on the equipment, not in the shower
    for sx2,sz2,sname,scol in [(filt_x,ft_h*0.5,"TT",C_HEATER),(pump_x,ph_p*0.5,"PT",C_ACCENT),
                                (0,-th*0.2,"LT",C_FRESH),(filt_x,ft_h*0.3,"TU",C_UV_GLOW)]:
        v,f=_solid_cylinder(8*s,0,15*s,12)
        meshes.append(Mesh(v,f,scol,sname,pivot=(sx2,0,sz2)))
        v,f=_sphere(sx2,0,sz2+15*s,4*s,6)
        blink=C_LED_ON if (angle*2+sx2)%1.0<0.5 else C_LED_OFF
        meshes.append(Mesh(v,f,blink,""))
    # Solenoid valves with coil detail — on equipment pipes
    for vx,vz,vname in [(filt_x-30*s,-10*s,"SV-1"),(pump_x-30*s,ph_p*0.8,"SV-2"),(heat_x,hp_h*0.3,"SV-3")]:
        v,f=_box(vx,0,vz,25*s,25*s,20*s); meshes.append(Mesh(v,f,C_WARN,vname))
        v,f=_cylinder(15*s,vz+10*s,vz+14*s,12)
        meshes.append(Mesh(v,f,C_METAL,""))
    # Flow arrows — show reverse flow during backwash, forward flow otherwise
    ft2=(angle*0.5)%1.0
    if is_backwash:
        # Reverse flow: pump pushes water TOP-DOWN through filter, out bottom drain
        bw_t=(angle*1.0)%1.0
        # Flow from pump back to filter top (reverse)
        fps=[(pump_x+(filt_x-pump_x)*bw_t,0,ph_p*0.7+bw_t*(ft_h*0.9-ph_p*0.7)),
             # Down through filter (reverse flow)
             (filt_x,0,ft_h-bw_t*ft_h),
             # Out bottom drain port to sewer
             (filt_x+bw_t*80*s,0,-15*s-bw_t*(th*0.9-15*s))]
        for fp in fps:
            v,f=_box(fp[0],fp[1],fp[2],5*s,5*s,5*s)
            meshes.append(Mesh(v,f,C_WARN,"BW Flow"))
        # Chemical wash indicator (pulsing orange particles near chemical reservoir)
        if csm.chemical_wash_active:
            for ci in range(3):
                cz=ft_h*0.5+math.sin(angle*5+ci)*10*s
                v,f=_sphere(filt_x+ft_od/2+25*s,0,cz,3*s,6)
                meshes.append(Mesh(v,f,C_WARN,"Chem"))
    else:
        # Normal forward flow path
        fps=[(tw*0.4*ft2,0,-th*0.3+ft2*10*s),
             (filt_x,0,ft2*ft_h),
             (filt_x+(pump_x-filt_x)*ft2,0,ft_h*0.9-ft2*(ft_h*0.9-ph_p*0.7)),
             (pump_x+(heat_x-pump_x)*ft2,0,ph_p*0.5),
             (heat_x,0,hp_h+ft2*(hm+hh-hp_h)),
             (heat_x*(1-ft2),0,hm+hh)]
        for fp in fps:
            v,f=_box(fp[0],fp[1],fp[2],5*s,5*s,5*s)
            col=C_WATER_HOT if fp[2]>hp_h else C_FLOW_ARROW
            meshes.append(Mesh(v,f,col,""))
    # LED status strip on top rail
    for li in range(5):
        lx=-pw*0.3+li*pw*0.15
        blink_col=C_LED_ON if (angle*3+li*0.3)%1.0<0.7 else C_LED_OFF
        v,f=_sphere(lx,pd/2,ph+ft,3*s,6)
        meshes.append(Mesh(v,f,blink_col,""))
    return meshes


def build_tub(angle,csm=None):
    meshes=[]; s=TUB_DISP
    # Ground plane
    v,f=_box(0,0,-30*s,3000*s,2000*s,5*s)
    meshes.append(Mesh(v,f,C_GROUND,""))
    tw=TUB["tub_w_mm"]*s; td=TUB["tub_d_mm"]*s; th=TUB["tub_h_mm"]*s
    # Tub body
    v,f=_box(0,0,th/2,tw,td,th); meshes.append(Mesh(v,f,C_TANK,"Tub Body"))
    # Tub rim
    v,f=_box(0,0,th-5*s,tw+10*s,td+10*s,10*s)
    meshes.append(Mesh(v,f,C_CHROME,"Tub Rim"))
    # Water with ripple
    sd=TUB["tub_soak_depth_mm"]*s; wl=sd*(0.85+0.05*math.sin(angle*1.5))
    v,f=_box(0,0,wl/2,tw*0.88,td*0.88,wl); meshes.append(Mesh(v,f,C_WATER,"Soaking Water"))
    # Water surface highlight
    v,f=_box(0,0,wl-1*s,tw*0.85,td*0.85,2*s)
    meshes.append(Mesh(v,f,C_FRESH,""))
    # Drain at bottom of tub
    v,f=_solid_cylinder(20*s,th*0.05,th*0.08,12)
    meshes.append(Mesh(v,f,C_DRAIN_GRATE,"Tub Drain"))
    # Showerhead with detail
    hd=TUB["head_d_mm"]*s; hm=TUB["head_mount_h_mm"]*s; hh=80*s
    v,f=_box(0,td/2-30*s,hm+hh+10*s,60*s,15*s,8*s)
    meshes.append(Mesh(v,f,C_CHROME,"Mount Plate"))
    v,f=_cone(hd/2,hd/3,hm,hm+hh,20); meshes.append(Mesh(v,f,C_CHROME,"Showerhead"))
    v,f=_pipe((0,td/2-80*s,hm+hh+5*s),(0,0,hm+hh+5*s),10*s,8); meshes.append(Mesh(v,f,C_CHROME,"Shower Arm"))
    v,f=_sphere(0,0,hm-5*s,hd*0.35,10)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Nozzle"))
    for i in range(40):
        a=2*math.pi*i/40; r=hd*0.4*(0.4+0.6*((angle*2+i*0.3)%1.0))
        z=hm-abs(math.sin(angle*3+i*0.4))*(hm-th)
        v,f=_box(r*math.cos(a),r*math.sin(a)*0.3,z,6*s,6*s,6*s)
        meshes.append(Mesh(v,f,C_WATER,""))
    # Buffer tank with end caps
    bw=TUB["buffer_w_mm"]*s; bd=TUB["buffer_d_mm"]*s; bh=TUB["buffer_h_mm"]*s
    v,f=_box(0,0,-bh/2,bw,bd,bh); meshes.append(Mesh(v,f,C_TANK,"Buffer Tank"))
    v,f=_solid_cylinder(bw/2*0.98,0,8*s,16)
    meshes.append(Mesh(v,f,C_METAL,"Tank Cap Top"))
    v,f=_solid_cylinder(bw/2*0.98,-bh,-bh+8*s,16)
    meshes.append(Mesh(v,f,C_METAL,"Tank Cap Bottom"))
    wl2=bh*0.55*(0.5+0.1*math.sin(angle*2+1))
    v,f=_box(0,0,-bh+wl2/2,bw*0.85,bd*0.85,wl2); meshes.append(Mesh(v,f,C_RECYCLED,"Recycled Water"))
    v,f=_box(0,0,-bh+wl2+1*s,bw*0.82,bd*0.82,2*s)
    meshes.append(Mesh(v,f,C_WATER,""))
    # === Equipment outside the tub (to the right) ===
    equip_x=tw/2+80*s  # start 80mm beyond right edge of tub
    # Filter tube with end caps
    ft_od=FILTRATION["tube_od_mm"]*s; ft_h=FILTRATION["tube_h_mm"]*s*0.8
    fx=equip_x+ft_od/2
    v,f=_cylinder(ft_od/2,0,ft_h,24); meshes.append(Mesh(v,f,C_FILTER,"Filter Tube",pivot=(fx,0,0)))
    v,f=_solid_cylinder(ft_od/2*1.05,-5*s,5*s,20)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(fx,0,0)))
    v,f=_solid_cylinder(ft_od/2*1.05,ft_h-5*s,ft_h+5*s,20)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(fx,0,0)))
    sh=ft_h/5; cols=[C_FILTER,(100,80,50),(80,120,100),(60,100,140),C_UV]
    for i in range(5):
        v,f=_cylinder(ft_od/2*0.8,i*sh,(i+1)*sh,20)
        meshes.append(Mesh(v,f,cols[i],["Pre","Carbon","Micro","Ultra","UV"][i],pivot=(fx,0,0)))
        v,f=_cylinder(ft_od/2*0.82,i*sh-1*s,i*sh+1*s,20)
        meshes.append(Mesh(v,f,C_METAL_DARK,"",pivot=(fx,0,0)))
    # UV glow
    glow=0.5+0.5*math.sin(angle*4)
    uv_col=tuple(int(c*glow*0.6+40) for c in C_UV_GLOW)
    v,f=_solid_cylinder(ft_od/2*0.5,ft_h-15*s,ft_h,16)
    meshes.append(Mesh(v,f,uv_col,"UV Glow",pivot=(fx,0,0)))
    # Pump with base
    pd_p=PUMP["d_mm"]*s; ph_p=PUMP["h_mm"]*s; px=fx+ft_od/2+60*s+pd_p/2
    v,f=_box(px,0,-2*s,pd_p*1.4,pd_p*1.4,4*s)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Pump Base"))
    v,f=_solid_cylinder(pd_p/2,0,ph_p,20); meshes.append(Mesh(v,f,C_PUMP,"Pump",spin=2.0,pivot=(px,0,ph_p/2)))
    v,f=_cylinder(pd_p/2*1.1,ph_p*0.3,ph_p*0.4,16)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(px,0,ph_p/2)))
    # Induction heater with base
    hp_d=HEATER["pipe_d_mm"]*s; hp_h=HEATER["pipe_h_mm"]*s; coil_d=HEATER["coil_d_mm"]*s
    hx=px+pd_p/2+60*s+hp_d/2
    v,f=_box(hx,0,-2*s,hp_d*1.5,hp_d*1.5,4*s)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Heater Base"))
    v,f=_cylinder(hp_d/2,0,hp_h,16); meshes.append(Mesh(v,f,C_HEATER,"Induction Pipe",pivot=(hx,0,0)))
    v,f=_solid_cylinder(hp_d/2*1.1,-3*s,3*s,12)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(hx,0,0)))
    v,f=_solid_cylinder(hp_d/2*1.1,hp_h-3*s,hp_h+3*s,12)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(hx,0,0)))
    for ci in range(8):
        v,f=_torus(coil_d/2,4*s,10,4); meshes.append(Mesh(v,f,C_COIL,"",pivot=(hx,0,(ci+0.5)*hp_h/8)))
    # Pipes — routed outside the tub
    v,f=_pipe((-bw*0.3,0,-bh*0.3),(0,0,-th*0.4),8*s); meshes.append(Mesh(v,f,C_PIPE,"Drain"))
    v,f=_pipe((0,0,-th*0.4),(fx,0,-10*s),6*s); meshes.append(Mesh(v,f,C_PIPE,"Tank->Filter"))
    v,f=_pipe((fx,0,-10*s),(fx,0,0),6*s); meshes.append(Mesh(v,f,C_PIPE,""))
    v,f=_pipe((fx,0,ft_h*0.9),(px,0,ph_p*0.7),6*s); meshes.append(Mesh(v,f,C_PIPE,"Filter->Pump"))
    v,f=_pipe((px,0,ph_p*0.5),(hx,0,hp_h*0.5),6*s); meshes.append(Mesh(v,f,C_PIPE,"Pump->Heater"))
    # Hot pipe: up from heater, then over to showerhead
    v,f=_pipe((hx,0,hp_h),(hx,0,hm+hh),10*s); meshes.append(Mesh(v,f,C_PIPE_INSUL,"Hot Pipe"))
    v,f=_pipe((hx,0,hm+hh),(0,0,hm+hh),10*s); meshes.append(Mesh(v,f,C_PIPE_INSUL,""))
    # Pipe insulation bands
    for bz in [hm*0.3,hm*0.6,hm*0.9]:
        v,f=_cylinder(11*s,bz-2*s,bz+2*s,10)
        meshes.append(Mesh(v,f,C_METAL_DARK,"",pivot=(hx,0,0)))
    # Heat exchanger — behind the tub
    hx_w=100*s; hx_d=50*s; hx_h=60*s; hx_x=-bw*0.3; hx_z=-bh*0.4; hx_y=td/2+80*s
    v,f=_box(hx_x,hx_y,hx_z,hx_w,hx_d,hx_h); meshes.append(Mesh(v,f,C_PIPE_INSUL,"Heat Exchanger"))
    v,f=_box(hx_x-hx_w/2,hx_y,hx_z,4*s,hx_d*1.1,hx_h*1.1)
    meshes.append(Mesh(v,f,C_METAL,""))
    v,f=_box(hx_x+hx_w/2,hx_y,hx_z,4*s,hx_d*1.1,hx_h*1.1)
    meshes.append(Mesh(v,f,C_METAL,""))
    for ti in range(3):
        ty=hx_y-hx_d*0.25+ti*hx_d*0.25
        v,f=_pipe((hx_x-hx_w*0.4,ty,hx_z),(hx_x+hx_w*0.4,ty,hx_z),3*s,8)
        meshes.append(Mesh(v,f,C_WATER_HOT if ti<2 else C_FRESH,""))
    # Control panel
    cp_w=60*s; cp_h=90*s; cp_d=12*s
    v,f=_box(0,td/2+cp_d/2,hm,cp_w,cp_d,cp_h); meshes.append(Mesh(v,f,C_METAL_DARK,"Control Panel"))
    v,f=_box(0,td/2+cp_d/2-1*s,hm+cp_h*0.15,cp_w*0.7,cp_d*0.1,cp_h*0.25)
    glow_col=tuple(min(255,int(c+60)) for c in C_ACCENT)
    meshes.append(Mesh(v,f,glow_col,"Display"))
    # Sensor mounts with LED
    for sx2,sz2,sname,scol in [(fx,ft_h*0.5,"TT",C_HEATER),(px,ph_p*0.5,"PT",C_ACCENT),
                                (0,-bh*0.2,"LT",C_FRESH)]:
        v,f=_solid_cylinder(6*s,0,12*s,10)
        meshes.append(Mesh(v,f,scol,sname,pivot=(sx2,0,sz2)))
        v,f=_sphere(sx2,0,sz2+12*s,3*s,6)
        blink=C_LED_ON if (angle*2+sx2)%1.0<0.5 else C_LED_OFF
        meshes.append(Mesh(v,f,blink,""))
    return meshes


def build_house(angle,csm=None):
    meshes=[]; s=HOUSE_DISP
    # Ground plane
    v,f=_box(0,0,-30*s,30000*s,20000*s,5*s)
    meshes.append(Mesh(v,f,C_GROUND,""))
    # Grass border
    v,f=_box(0,0,-25*s,28000*s,18000*s,3*s)
    meshes.append(Mesh(v,f,C_GRASS,""))
    bw=HOUSE["building_w_mm"]*s; bd=HOUSE["building_d_mm"]*s; bh=HOUSE["building_h_mm"]*s
    # Building walls
    v,f=_box(0,0,bh/2,bw,bd,bh); meshes.append(Mesh(v,f,C_BUILDING,"Shower House"))
    # Roof
    v,f=_box(0,0,bh,bw+20*s,bd+20*s,15*s)
    meshes.append(Mesh(v,f,C_ROOF,"Roof"))
    # Roof detail strips
    for ri in range(5):
        rx=-bw*0.3+ri*bw*0.15
        v,f=_box(rx,0,bh+15*s,8*s,bd+20*s,5*s)
        meshes.append(Mesh(v,f,C_METAL_DARK,""))
    # Epoxy floor with tile pattern
    v,f=_box(0,0,0,bw*0.98,bd*0.98,5*s); meshes.append(Mesh(v,f,C_FLOOR_EP,"Epoxy Floor"))
    v,f=_grid_plane(0,0,3*s,bw*0.95,bd*0.95,6,5)
    meshes.append(Mesh(v,f,C_TILE_DARK,""))
    # Entrance door (front wall)
    dw=120*s; dh=200*s
    v,f=_box(0,-bd/2-dh*0.01,dh/2,dw,8*s,dh)
    meshes.append(Mesh(v,f,C_DOOR,"Entrance"))
    # Door frame
    v,f=_box(0,-bd/2,dh/2,dw+15*s,15*s,dh+15*s)
    meshes.append(Mesh(v,f,C_CHROME,"Door Frame"))
    # Windows on side walls
    for wi in range(3):
        wx=-bw*0.3+wi*bw*0.3
        v,f=_box(wx,bd/2,bh*0.6,80*s,5*s,60*s)
        meshes.append(Mesh(v,f,C_SKYLIGHT,"Window"))
        v,f=_box(-bw/2,wx*0.5,bh*0.6,5*s,80*s,60*s)
        meshes.append(Mesh(v,f,C_SKYLIGHT,""))
    # Stalls with detail
    n=HOUSE["stalls"]; sw=HOUSE["stall_w_mm"]*s; sd=HOUSE["stall_d_mm"]*s; sh=HOUSE["stall_h_mm"]*s
    rs=bd*0.35
    for row in range(2):
        yo=-rs/2+row*rs
        for i in range(n//2):
            xo=-bw*0.4+i*sw*1.1
            # Stall walls
            v,f=_box(xo,yo-sd/2,sh/2,5*s,sd,sh); meshes.append(Mesh(v,f,C_STALL_WALL,""))
            v,f=_box(xo+sw/2,yo,sh/2,sw,5*s,sh); meshes.append(Mesh(v,f,C_STALL_WALL,""))
            # Chrome stall frame
            v,f=_box(xo+sw/2,yo-sd/2,sh,sw,5*s,5*s)
            meshes.append(Mesh(v,f,C_CHROME,""))
            v,f=_box(xo,yo-sd/2,sh,5*s,sd,5*s)
            meshes.append(Mesh(v,f,C_CHROME,""))
            # Showerhead with nozzle
            v,f=_cone(15*s,10*s,sh*0.8,sh*0.85,12); meshes.append(Mesh(v,f,C_CHROME,"",pivot=(xo,yo,0)))
            v,f=_sphere(xo,yo,sh*0.8-3*s,8*s,8)
            meshes.append(Mesh(v,f,C_METAL_DARK,""))
            # Water spray
            for j in range(6):
                a=2*math.pi*j/6; r=20*s*(0.3+0.7*((angle*2+j*0.5+i*0.3+row*0.7)%1.0))
                z=sh*0.8-abs(math.sin(angle*3+j+i))*sh*0.6
                v,f=_box(xo+r*math.cos(a)*0.3,yo+r*math.sin(a)*0.3,z,3*s,3*s,3*s)
                meshes.append(Mesh(v,f,C_WATER,""))
            # LED indicator per stall
            blink=C_LED_ON if (angle*2+i+row*3)%1.0<0.6 else C_LED_OFF
            v,f=_sphere(xo+sw/2,yo-sd/2,sh+5*s,4*s,6)
            meshes.append(Mesh(v,f,blink,""))
    # Central eq tank with dome lid
    et_d=HOUSE["eq_tank_d_mm"]*s; et_h=HOUSE["eq_tank_h_mm"]*s; et_y=bd*0.42
    v,f=_cylinder(et_d/2,0,et_h,28); meshes.append(Mesh(v,f,C_TANK,"Eq Tank",pivot=(0,et_y,et_h/2)))
    # Tank base ring
    v,f=_cylinder(et_d/2*1.1,0,5*s,24)
    meshes.append(Mesh(v,f,C_METAL_DARK,"",pivot=(0,et_y,0)))
    # Dome lid
    v,f=_dome(0,et_y,et_h,et_d/2*0.5,14)
    meshes.append(Mesh(v,f,C_METAL,"Tank Lid"))
    # Water level
    wl=et_h*0.6*(0.7+0.1*math.sin(angle*1.5))
    v,f=_solid_cylinder(et_d/2*0.9,0,wl,24); meshes.append(Mesh(v,f,C_RECYCLED,"Recycled Water",pivot=(0,et_y,wl/2)))
    # Water surface
    v,f=_solid_cylinder(et_d/2*0.88,wl-2*s,wl+1*s,24)
    meshes.append(Mesh(v,f,C_WATER,"",pivot=(0,et_y,wl/2)))
    # Treatment skid with base
    sk_w=HOUSE["skid_w_mm"]*s; sk_d=HOUSE["skid_d_mm"]*s; sk_h=HOUSE["skid_h_mm"]*s; sk_x=et_d*0.8
    v,f=_box(sk_x,et_y,-2*s,sk_w*1.1,sk_d*1.1,4*s)
    meshes.append(Mesh(v,f,C_METAL_DARK,"Skid Base"))
    v,f=_box(sk_x,et_y,sk_h/2,sk_w,sk_d,sk_h); meshes.append(Mesh(v,f,C_FILTER,"Treatment Skid"))
    # Skid end plates
    v,f=_box(sk_x-sk_w/2,et_y,sk_h/2,4*s,sk_d*1.05,sk_h*1.05)
    meshes.append(Mesh(v,f,C_METAL,""))
    v,f=_box(sk_x+sk_w/2,et_y,sk_h/2,4*s,sk_d*1.05,sk_h*1.05)
    meshes.append(Mesh(v,f,C_METAL,""))
    for i in range(5):
        fy=et_y-sk_d*0.3+i*sk_d*0.15; fz=sk_h*0.7
        v,f=_solid_cylinder(20*s,0,sk_h*0.5,16)
        col=[C_FILTER,(100,80,50),(80,120,100),(60,100,140),C_UV][i]
        meshes.append(Mesh(v,f,col,["Pre","Carbon","Micro","Ultra","UV"][i],pivot=(sk_x-sk_w*0.3,fy,fz)))
        # Band ring
        v,f=_cylinder(22*s,sk_h*0.1,sk_h*0.12,14)
        meshes.append(Mesh(v,f,C_METAL_DARK,"",pivot=(sk_x-sk_w*0.3,fy,fz)))
    # Manifold
    md=HOUSE["manifold_d_mm"]*s; ml=HOUSE["manifold_len_mm"]*s
    v,f=_cylinder(md/2,0,ml,16); meshes.append(Mesh(v,f,C_RECYCLED,"Manifold",pivot=(0,0,sh*0.9),tilt=(0,math.pi/2)))
    # Manifold end caps
    v,f=_solid_cylinder(md/2*1.1,-5*s,5*s,12)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(0,0,sh*0.9),tilt=(0,math.pi/2)))
    v,f=_solid_cylinder(md/2*1.1,ml-5*s,ml+5*s,12)
    meshes.append(Mesh(v,f,C_METAL,"",pivot=(0,0,sh*0.9),tilt=(0,math.pi/2)))
    # Risers
    for row in range(2):
        yo=-rs/2+row*rs
        for i in range(n//2):
            xo=-bw*0.4+i*sw*1.1
            v,f=_pipe((xo,yo,sh*0.9),(xo,yo,sh*0.8),4*s,6); meshes.append(Mesh(v,f,C_PIPE,""))
    # Signage with post
    v,f=_pipe((0,-bd*0.45,0),(0,-bd*0.45,sh*0.4),6*s,8)
    meshes.append(Mesh(v,f,C_METAL,"Sign Post"))
    v,f=_box(0,-bd*0.45,sh*0.5,80*s,25*s,4*s); meshes.append(Mesh(v,f,C_SIGN,"Recycled Water Sign"))
    # Skylights with frames
    for i in range(4):
        sx=-bw*0.3+i*bw*0.2
        v,f=_box(sx,0,bh,40*s,60*s,3*s); meshes.append(Mesh(v,f,C_SKYLIGHT,"Skylight"))
        v,f=_box(sx,0,bh,44*s,64*s,5*s); meshes.append(Mesh(v,f,C_CHROME,""))
    # Interior LED lighting strips
    for li in range(6):
        lx=-bw*0.35+li*bw*0.14
        blink=C_LED_ON if (angle*1.5+li*0.4)%1.0<0.8 else C_LED_OFF
        v,f=_sphere(lx,0,bh-10*s,5*s,6)
        meshes.append(Mesh(v,f,blink,""))
    return meshes


# === SECTION 4: SAVINGS SIMULATION MODEL ===

class ControlStateMachine:
    """Tracks the shower system's operational state and transitions.
    In public mode: enforces per-user isolation — each user gets fresh water,
    which is drained to sewer after use. Water is NEVER shared between users."""
    def __init__(self):
        self.state="STANDBY"; self.state_time=0.0; self.prev_state="STANDBY"
        self.cycle_count=0; self.user_count=0
        self.backflush_count=0; self.disinfect_count=0
        self.fresh_fill_gal=0.0; self.recirc_time_min=0.0
        self.purge_count=0; self.error_state=None
        self.isolation_mode=True  # per-user isolation (public facility default)
        self.water_drained_gal=0.0  # total water discarded to sewer after users
        self.backwash_gal_drained=0.0  # water flushed during backwash cleaning
        self.backwash_active=False  # flag for 3D/P&ID rendering
        self.chemical_wash_active=False  # chemical wash sub-cycle

    def update(self,dt,angle,model):
        self.state_time+=dt
        if self.state=="FRESH":
            self.fresh_fill_gal+=dt*0.5
            if self.fresh_fill_gal>=RECIRC["initial_fill_gal"]:
                self.transition("RECIRC")
        elif self.state=="RECIRC":
            self.recirc_time_min+=dt/60.0
            if self.state_time>RECIRC["backflush_interval_min"]*60:
                self.transition("BACKFLUSH")
        elif self.state=="BACKFLUSH":
            self.backwash_active=True
            # Track backwash water drained
            self.backwash_gal_drained+=dt*FILTRATION["backwash_flow_gpm"]/60.0
            # Phase 1: reverse flush (first 70% of duration)
            phase1_dur=FILTRATION["backwash_duration_s"]*0.7
            if self.state_time>phase1_dur and not self.chemical_wash_active:
                # Phase 2: chemical wash soak (if interval reached)
                self.chemical_wash_active=True
            if self.state_time>FILTRATION["backwash_duration_s"]:
                self.backflush_count+=1
                self.backwash_active=False
                self.chemical_wash_active=False
                self.transition("RECIRC")
        elif self.state=="DISINFECT":
            if self.state_time>30.0:
                self.disinfect_count+=1
                self.transition("STANDBY")
        elif self.state=="PURGE":
            if self.state_time>20.0:
                self.purge_count+=1
                self.transition("STANDBY")
        elif self.state=="STANDBY":
            pass

    def transition(self,new_state):
        self.prev_state=self.state; self.state=new_state; self.state_time=0.0
        if new_state=="RECIRC" and self.prev_state=="FRESH":
            self.cycle_count+=1
        if new_state=="FRESH":
            self.fresh_fill_gal=0.0; self.user_count+=1
        if new_state=="BACKFLUSH":
            self.backwash_active=True; self.chemical_wash_active=False

    def trigger_user_start(self):
        self.transition("FRESH")

    def trigger_user_end(self):
        if self.state=="RECIRC":
            self.water_drained_gal+=self.fresh_fill_gal  # drain to sewer
            self.fresh_fill_gal=0.0
            self.transition("DISINFECT")
        else: self.transition("STANDBY")

    def trigger_backwash(self):
        """Manually trigger reverse-flow backwash cleaning at any time."""
        if self.state in ("RECIRC","STANDBY"):
            self.transition("BACKFLUSH")

    def emergency_purge(self):
        self.transition("PURGE")

    def state_color(self):
        return {"FRESH":C_FRESH,"RECIRC":C_GOOD,"BACKFLUSH":C_WARN,
                "PURGE":C_BAD,"STANDBY":C_TEXT_DIM,"DISINFECT":C_UV_GLOW}.get(self.state,C_TEXT)


class LiveSensors:
    """Simulates live sensor readings with realistic noise."""
    def __init__(self):
        self.temp_f=HEATER["target_temp_f"]; self.flow_gpm=0.0
        self.pressure_psi=0.0; self.turbidity_ntu=0.5
        self.conductivity_us=200.0; self.level_mm=0.0
        self.soap_ppm=0.0; self.uv_active=False; self.pump_rpm=0.0

    def update(self,dt,angle,csm):
        import random
        noise=lambda base,amp: base+random.gauss(0,amp)
        if csm.state=="RECIRC":
            self.temp_f=noise(HEATER["target_temp_f"],0.8)
            self.flow_gpm=noise(STALL["flow_gpm"],0.15)
            self.pressure_psi=noise(PUMP["rated_psi"],1.5)
            self.turbidity_ntu=noise(0.8,0.15)
            self.conductivity_us=noise(250.0,15.0)
            self.level_mm=noise(180.0,3.0)
            self.soap_ppm=noise(SOAP_FILTRATION["soap_essence_target_ppm"],2.0)
            self.uv_active=True; self.pump_rpm=noise(3200,50)
        elif csm.state=="FRESH":
            self.temp_f=noise(72.0,1.0); self.flow_gpm=noise(3.0,0.2)
            self.pressure_psi=noise(25.0,1.0); self.turbidity_ntu=noise(0.3,0.05)
            self.conductivity_us=noise(180.0,10.0); self.level_mm+=dt*8.0
            self.soap_ppm=0.0; self.uv_active=False; self.pump_rpm=noise(2800,40)
        elif csm.state=="BACKFLUSH":
            # Reverse-flow backwash: pump pushes water backward through filter
            self.temp_f=noise(75.0,2.0); self.flow_gpm=noise(FILTRATION["backwash_flow_gpm"],0.3)
            self.pressure_psi=noise(40.0,2.0)  # higher pressure in reverse
            # Turbidity spikes as debris is dislodged from filter mesh
            turb_base=8.0 if csm.state_time<FILTRATION["backwash_duration_s"]*0.7 else 3.0
            self.turbidity_ntu=noise(turb_base,1.5)
            self.conductivity_us=noise(450.0,30.0)  # elevated from flushed contaminants
            self.level_mm=noise(140.0,5.0)  # dropping as drain is open
            self.soap_ppm=noise(60.0,10.0)  # soap residue flushed out
            self.uv_active=False; self.pump_rpm=noise(3500,80)  # pump running in reverse
        elif csm.state=="DISINFECT":
            self.temp_f=noise(80.0,1.0); self.flow_gpm=0.0; self.pressure_psi=0.0
            self.turbidity_ntu=noise(0.5,0.1); self.conductivity_us=noise(220.0,10.0)
            self.level_mm=noise(180.0,2.0); self.soap_ppm=noise(5.0,1.0)
            self.uv_active=True; self.pump_rpm=0.0
        else:  # STANDBY / PURGE
            self.temp_f=noise(72.0,0.5); self.flow_gpm=0.0; self.pressure_psi=0.0
            self.turbidity_ntu=noise(0.3,0.05); self.conductivity_us=noise(200.0,5.0)
            self.level_mm=noise(50.0,2.0); self.soap_ppm=0.0
            self.uv_active=False; self.pump_rpm=0.0

    def alerts(self):
        a=[]
        if self.turbidity_ntu>SENSORS["turbidity"]["alert"]: a.append("TURBIDITY HIGH")
        if self.conductivity_us>SENSORS["conductivity"]["alert"]: a.append("CONDUCTIVITY HIGH")
        if self.temp_f>HEATER["temp_range_max_f"]: a.append("TEMP OVER RANGE")
        if self.temp_f<HEATER["temp_range_min_f"] and self.flow_gpm>0: a.append("TEMP LOW")
        return a


class SavingsModel:
    def __init__(self):
        self.mode="stall"; self.shower_duration_min=45.0; self.num_showers=1

    def conventional_usage(self,duration_min,n=1):
        gal=CONVENTIONAL["flow_gpm"]*duration_min*n
        kwh=energy_to_heat_gal(gal,CONVENTIONAL["inlet_temp_f"],CONVENTIONAL["temp_f"])
        wc=gal*(COST["water_per_gal"]+COST["sewer_per_gal"])
        ec=kwh*COST["electricity_per_kwh"]
        return {"water_gal":gal,"energy_kwh":kwh,"water_cost":wc,"energy_cost":ec,"total_cost":wc+ec}

    def recirc_usage(self,duration_min,n=1):
        if self.mode=="house":
            flow=HOUSE["stall_flow_gpm"]*n; fill=RECIRC["initial_fill_gal"]*n
        elif self.mode=="tub":
            flow=TUB["flow_gpm"]; fill=TUB["buffer_cap_gal"]
        else:
            flow=STALL["flow_gpm"]; fill=RECIRC["initial_fill_gal"]
        hours=duration_min/60.0
        makeup=RECIRC["makeup_per_hour_gal"]*hours*n
        nbf=max(1,int(duration_min/RECIRC["backflush_interval_min"]))
        bf=RECIRC["filter_flush_gal"]*nbf*n
        total_gal=fill*n+makeup+bf
        total_flow=flow*duration_min*n
        dt_pass=(HEATER["target_temp_f"]-HEATER["inlet_temp_f"])*(1.0-RECIRC["heat_recovery_frac"])
        kwh_heat=energy_to_heat_gal(total_flow,HEATER["target_temp_f"]-dt_pass,HEATER["target_temp_f"])/HEATER["efficiency"]
        kwh_pump=(PUMP["power_w"]/1000.0)*hours*max(1,n if self.mode!="house" else 1)
        kwh_uv=0.040*hours
        total_kwh=kwh_heat+kwh_pump+kwh_uv
        wc=total_gal*(COST["water_per_gal"]+COST["sewer_per_gal"])
        ec=total_kwh*COST["electricity_per_kwh"]
        return {"water_gal":total_gal,"energy_kwh":total_kwh,"kwh_heat":kwh_heat,
                "kwh_pump":kwh_pump,"kwh_uv":kwh_uv,"water_cost":wc,"energy_cost":ec,
                "total_cost":wc+ec,"initial_fill":fill*n,"makeup_gal":makeup,
                "backflush_gal":bf,"total_flow_gal":total_flow}

    def savings(self,duration_min,n=1):
        c=self.conventional_usage(duration_min,n); r=self.recirc_usage(duration_min,n)
        ws=c["water_gal"]-r["water_gal"]; wp=(ws/c["water_gal"]*100) if c["water_gal"]>0 else 0
        es=c["energy_kwh"]-r["energy_kwh"]; ep=(es/c["energy_kwh"]*100) if c["energy_kwh"]>0 else 0
        ms=c["total_cost"]-r["total_cost"]; mp=(ms/c["total_cost"]*100) if c["total_cost"]>0 else 0
        hw=c["water_gal"]-r["initial_fill"]-r["makeup_gal"]
        return {"conventional":c,"recirc":r,"water_saved_gal":ws,"water_saved_pct":wp,
                "energy_saved_kwh":es,"energy_saved_pct":ep,"money_saved":ms,
                "money_saved_pct":mp,"hot_water_saved_gal":hw}

    def annual_savings(self,spd=4,avg_min=30):
        d=self.savings(avg_min,1)
        return {"water_saved_gal_year":d["water_saved_gal"]*spd*365,
                "energy_saved_kwh_year":d["energy_saved_kwh"]*spd*365,
                "money_saved_year":d["money_saved"]*spd*365,
                "hot_water_saved_gal_year":d["hot_water_saved_gal"]*spd*365}

    def public_house_savings(self,spd=200,avg_min=15):
        """Public shower house: per-user isolation model.
        Each user gets fresh fill → shower (recirculating) → drain to sewer → disinfect.
        Water is NEVER shared between users. Savings come from on-site recirculation
        during each user's session, then water is discarded and replaced."""
        # Per-user session: fresh fill + recirc during shower + drain after
        s=self.savings(avg_min,1)
        # Conventional: fresh water for entire shower duration
        conv_gal=CONVENTIONAL["flow_gpm"]*avg_min  # per user
        # Recirc: only initial fill + makeup + backflush per user
        recirc_gal=s["recirc"]["water_gal"]  # per user (fill + makeup + backflush)
        # Water saved per user session (prolonged shower uses mostly recirculated water)
        water_saved_per_user=conv_gal-recirc_gal
        # Energy saved per user (heating only the small fill, not full conventional flow)
        energy_saved_per_user=s["energy_saved_kwh"]
        money_saved_per_user=s["money_saved"]
        # Disinfect energy cost per user (UV boost 30s + heat sanitize)
        disinfect_kwh=(0.040*ISOLATION["disinfect_duration_s"]/3600)+(HEATER["power_kw"]*ISOLATION["disinfect_duration_s"]/3600*0.3)
        disinfect_cost=disinfect_kwh*COST["electricity_per_kwh"]
        # Net per user (subtract disinfect overhead)
        net_money_per_user=money_saved_per_user-disinfect_cost
        net_energy_per_user=energy_saved_per_user-disinfect_kwh
        # Annual totals
        days=365
        return {"water_saved_gal_year":water_saved_per_user*spd*days,
                "energy_saved_kwh_year":net_energy_per_user*spd*days,
                "money_saved_year":net_money_per_user*spd*days,
                "hot_water_saved_gal_year":s["hot_water_saved_gal"]*spd*days,
                "per_user_water_saved":water_saved_per_user,
                "per_user_fill_gal":ISOLATION["per_user_fill_gal"],
                "per_user_drain_gal":ISOLATION["per_user_drain_gal"],
                "per_user_disinfect_kwh":disinfect_kwh,
                "isolation_protocol":ISOLATION["protocol"]}

    def environmental_impact(self,spd=4,avg_min=30):
        """CO2 savings: water treatment + energy + gas heating avoided."""
        d=self.savings(avg_min,1)
        annual_water=d["water_saved_gal"]*spd*365
        annual_energy=d["energy_saved_kwh"]*spd*365
        # CO2 from electricity saved (kWh -> kg)
        co2_energy=annual_energy*ENV["co2_per_kwh_kg"]
        # CO2 from water saved (treatment+distribution)
        co2_water=annual_water*ENV["co2_per_gal_water_kg"]
        # CO2 from gas heating avoided (conventional gas water heater)
        co2_gas=annual_water*ENV["gas_per_gal_heated_therm"]*ENV["co2_per_therm_kg"]
        total_co2=co2_energy+co2_water+co2_gas
        # Equivalent: trees planted (1 tree absorbs ~21 kg CO2/year)
        trees_equiv=total_co2/21.0
        # Equivalent: miles not driven (0.4 kg/mile)
        miles_equiv=total_co2/0.4
        return {"co2_saved_kg_year":total_co2,"co2_energy":co2_energy,
                "co2_water":co2_water,"co2_gas":co2_gas,
                "trees_equiv":trees_equiv,"miles_equiv":miles_equiv,
                "water_saved_gal_year":annual_water}

    def roi_analysis(self,spd=4,avg_min=30):
        """Return on investment: payback period, net savings over 10 years."""
        annual=self.annual_savings(spd,avg_min)
        # Total annual savings (money saved on water+energy) minus operating costs
        if self.mode=="house":
            capex=ROI["house_total_cost"]+ROI["house_install_cost"]
            opex=ROI["house_filter_annual"]+ROI["house_elec_annual"]+ROI["maintenance_annual_house"]
        else:
            capex=ROI["stall_unit_cost"]+ROI["stall_install_cost"]
            opex=ROI["stall_filter_annual"]+ROI["stall_elec_annual"]+ROI["maintenance_annual_stall"]
        net_annual=annual["money_saved_year"]-opex
        payback_years=capex/net_annual if net_annual>0 else 999
        net_10yr=net_annual*10-capex
        return {"capex":capex,"opex":opex,"net_annual":net_annual,
                "payback_years":payback_years,"net_10yr":net_10yr,
                "annual_money_saved":annual["money_saved_year"]}

    def pump_curve(self):
        """Pump performance curve: flow vs head pressure."""
        # Simplified centrifugal pump curve: H = H_max * (1 - (Q/Q_max)^2)
        points=[]
        for q_frac in np.linspace(0,1.2,20):
            q_gpm=PUMP["min_gpm"]+q_frac*(PUMP["max_gpm"]-PUMP["min_gpm"])
            h_psi=PUMP["rated_psi"]*(1-q_frac**2*0.7)
            points.append((q_gpm,h_psi))
        return points

    def system_head_curve(self):
        """System resistance curve: pressure needed vs flow rate."""
        # H_system = static_head + friction_loss * Q^2
        # Approximate: 5 PSI static + friction proportional to Q^2
        points=[]
        for q_frac in np.linspace(0,1.2,20):
            q_gpm=q_frac*PUMP["max_gpm"]
            h_psi=5.0+30.0*q_frac**2  # static + friction
            points.append((q_gpm,h_psi))
        return points


# === SECTION 5: UI / HUD ===

def draw_gradient_bg(screen,w,h):
    if not hasattr(draw_gradient_bg,'cache') or draw_gradient_bg.cache.get('size')!=(w,h):
        t=np.linspace(0,1,h).reshape(h,1)
        top=np.array(BG_TOP,dtype=float); bot=np.array(BG_BOT,dtype=float)
        grad=(top*(1-t)+bot*t).astype(np.uint8)
        col=np.broadcast_to(grad[:,None,:],(h,w,3)).copy()
        # Add subtle radial vignette
        yy,xx=np.mgrid[0:h,0:w]
        cx,cy=w/2,h/2; max_r=math.sqrt(cx*cx+cy*cy)
        r=np.sqrt((xx-cx)**2+(yy-cy)**2)/max_r
        vignette=(1-r*0.35).clip(0,1).astype(np.float32)
        for c in range(3):
            col[:,:,c]=(col[:,:,c]*vignette).astype(np.uint8)
        # Add subtle grid lines every 80px
        for gx in range(0,w,80):
            col[:,gx,:]=(col[:,gx,:]*1.15).clip(0,255).astype(np.uint8)
        for gy in range(0,h,80):
            col[gy,:,:]=(col[gy,:,:]*1.15).clip(0,255).astype(np.uint8)
        # Add starfield dots
        import random; random.seed(42)
        for _ in range(60):
            sx=random.randint(0,w-1); sy=random.randint(0,h-1)
            br=random.randint(20,60)
            col[sy,sx]=np.clip(col[sy,sx].astype(int)+br,0,255).astype(np.uint8)
        surf=pygame.surfarray.make_surface(col.swapaxes(0,1))
        draw_gradient_bg.cache={'surf':surf,'size':(w,h)}
    screen.blit(draw_gradient_bg.cache['surf'],(0,0))

def draw_panel(screen,x,y,w,h,title=None,font=None):
    # Gradient fill: top slightly lighter than bottom
    surf=pygame.Surface((w,h),pygame.SRCALPHA)
    for i in range(h):
        t=i/h
        r=int(C_PANEL[0]*(1-t*0.3)+C_PANEL_HI[0]*t*0.3)
        g=int(C_PANEL[1]*(1-t*0.3)+C_PANEL_HI[1]*t*0.3)
        b=int(C_PANEL[2]*(1-t*0.3)+C_PANEL_HI[2]*t*0.3)
        pygame.draw.line(surf,(r,g,b,225),(0,i),(w,i))
    screen.blit(surf,(x,y))
    # Border
    pygame.draw.rect(screen,C_PANEL_HI,(x,y,w,h),1)
    # Accent top border
    pygame.draw.line(screen,C_ACCENT,(x+2,y),(x+w-2,y),2)
    if title and font:
        screen.blit(font.render(title,True,C_ACCENT),(x+10,y+6))
        # Underline under title
        tw=font.size(title)[0]
        pygame.draw.line(screen,C_PANEL_HI,(x+10,y+24),(x+10+tw+4,y+24),1)

def draw_text(screen,text,x,y,font,color=C_TEXT,spacing=18):
    for line in text.split("\n"):
        screen.blit(font.render(line,True,color),(x,y)); y+=spacing
    return y

def draw_hud(screen,w,h,mode_name,angle,cam,font,font_sm,model,show_help,show_info):
    draw_panel(screen,0,0,w,40,font=font)
    screen.blit(font.render(f"ENDLESS SHOWER -- Recirculating Greywater System  |  MODE: {mode_name}  |  TAB: switch  H: help  I: info",True,C_ACCENT),(10,10))
    draw_panel(screen,0,h-30,w,30,font=font_sm)
    screen.blit(font_sm.render("TAB: mode | Mouse: orbit | Wheel: zoom | R-drag: pan | +/-: duration | U/D: user start/end | X: purge | E: exploded | S: sensors | M: spray | ESC: quit",True,C_TEXT_DIM),(10,h-22))
    # Right panel - live stats
    if mode_name not in ("SIM","PID","ELEC","BLUEPRINT","BOM","OPT","INSTALL"):
        px=w-280; py=50; draw_panel(screen,px,py,270,200,"LIVE TELEMETRY",font); y=py+35
        flow=STALL["flow_gpm"] if mode_name in ("STALL","TUB") else HOUSE["stall_flow_gpm"]
        stats=[f"Flow: {flow} GPM",f"Temp: {HEATER['target_temp_f']:.0f}F (target)",
               f"Inlet: {HEATER['inlet_temp_f']:.0f}F (post-filter)",f"Pump: {PUMP['power_w']}W  PSI: {PUMP['rated_psi']}",
               f"Heater: {HEATER['power_kw']}kW induction",f"Filter: {FILTRATION['stages']} stages",
               f"Recovery: {RECIRC['water_recovery_frac']*100:.0f}% water",f"Heat recovery: {RECIRC['heat_recovery_frac']*100:.0f}%",
               f"Initial fill: {RECIRC['initial_fill_gal']} gal"]
        for s in stats: screen.blit(font_sm.render(s,True,C_TEXT),(px+10,y)); y+=16
    if show_help:
        ht=("CONTROLS\n\nTAB ....... Switch mode (STALL/TUB/HOUSE/SIM/PID/ELEC/BLUEPRINT/BOM/OPT/INSTALL)\nMouse drag . Orbit camera\nWheel ..... Zoom\nR-drag .... Pan\n+/- ....... Shower duration (SIM)\n[/] ....... Number of showers\nL ......... Toggle part labels\nP ......... Pause animation\nR ......... Reset camera\nE ......... Toggle exploded view\nS ......... Toggle sensor panel\nM ......... Cycle spray mode\nU ......... User start (FRESH fill)\nD ......... User end (disinfect)\nB ......... Manual backwash (reverse-flow filter cleaning)\nX ......... Emergency purge\nH ......... Toggle help\nI ......... Toggle info panel\nESC ....... Quit")
        hw2,hh=420,380; hx=(w-hw2)//2; hy=(h-hh)//2
        draw_panel(screen,hx,hy,hw2,hh,"HELP",font); draw_text(screen,ht,hx+15,hy+40,font_sm,C_TEXT,18)
    if show_info:
        s=model.savings(45,1); a=model.annual_savings(4,30); p=model.public_house_savings(200,15)
        env=model.environmental_impact(4,30)
        roi=model.roi_analysis(4,30)
        it=("SYSTEM SPECIFICATION v2.0\n\n"
            f"Flow: {STALL['flow_gpm']} GPM (stall) / {TUB['flow_gpm']} GPM (tub) / {HOUSE['stall_flow_gpm']} GPM/stall (house)\n"
            f"Buffer: {STALL['tank_cap_gal']} gal (stall) / {TUB['buffer_cap_gal']} gal (tub) / {HOUSE['eq_tank_cap_gal']} gal (house)\n"
            f"\nFILTRATION ({FILTRATION['stages']} stages):\n"
            f"  1. Pre-filter: {FILTRATION['pre_filter_micron']}um (hair/debris)\n"
            f"  2. Activated carbon\n  3. Microfilter: {FILTRATION['micro_micron']}um\n"
            f"  4. Ultrafilter: {FILTRATION['ultra_micron']}um\n  5. UV: {FILTRATION['uv_wavelength_nm']}nm, {FILTRATION['uv_dose_mj_cm2']} mJ/cm2\n"
            f"\nBACKWASH SELF-CLEANING:\n"
            f"  Mesh: {FILTRATION['mesh_cartridge_material']}\n"
            f"  Layers: {FILTRATION['mesh_layers']} ({', '.join(str(p)+'um' for p in FILTRATION['mesh_pore_sizes_um'])})\n"
            f"  Reverse flow: {FILTRATION['backwash_flow_gpm']} GPM for {FILTRATION['backwash_duration_s']}s\n"
            f"  Interval: every {FILTRATION['backwash_interval_min']}min  Recovery: {FILTRATION['backwash_recovery_pct']}%\n"
            f"  Chemical wash: {FILTRATION['chemical_wash']}\n"
            f"\nHEATING:\n  Induction: {HEATER['power_kw']}kW, {HEATER['efficiency']*100:.0f}% eff\n"
            f"  Target: {HEATER['target_temp_f']:.0f}F  Coil: {HEATER['coil_turns']} turns\n"
            f"\nHEAT RECOVERY:\n  {HEAT_RECOVERY['type'][:40]}\n  Effectiveness: {HEAT_RECOVERY['effectiveness']*100:.0f}%\n"
            f"\nSOAP FILTRATION:\n  Residual: {SOAP_FILTRATION['soap_essence_target_ppm']}ppm  Removal: {SOAP_FILTRATION['overall_soap_removal']*100:.0f}%\n"
            f"  Biofilm: {SOAP_FILTRATION['biofilm_control']}\n"
            f"\nSPRAY MODES: {', '.join(s['name'] for s in SPRAY_MODES)}\n"
            f"\nVANDAL RESISTANCE:\n  {VANDAL['panel_material']}\n  {VANDAL['fasteners']}\n"
            f"\nPER-USER ISOLATION (Public):\n  {ISOLATION['protocol']}\n"
            f"  Fill: {ISOLATION['per_user_fill_gal']}gal/user  Drain: {ISOLATION['per_user_drain_gal']}gal/user\n"
            f"  Disinfect: {ISOLATION['disinfect_duration_s']}s between users  No cross-sharing\n"
            f"  Residential: reuse loop, daily disinfect\n"
            f"\nSAVINGS (45-min shower):\n"
            f"  Water: {s['water_saved_gal']:.1f} gal ({s['water_saved_pct']:.0f}%)\n"
            f"  Hot water: {s['hot_water_saved_gal']:.1f} gal\n"
            f"  Energy: {s['energy_saved_kwh']:.2f} kWh ({s['energy_saved_pct']:.0f}%)\n"
            f"  Money: ${s['money_saved']:.2f} ({s['money_saved_pct']:.0f}%)\n"
            f"\nANNUAL (4/day, 30min):\n"
            f"  Water: {a['water_saved_gal_year']:,.0f} gal/yr\n  Energy: {a['energy_saved_kwh_year']:,.0f} kWh/yr\n"
            f"  Money: ${a['money_saved_year']:,.0f}/yr\n  Hot water: {a['hot_water_saved_gal_year']:,.0f} gal/yr\n"
            f"\nPUBLIC HOUSE (200/day, 15min):\n"
            f"  Water: {p['water_saved_gal_year']:,.0f} gal/yr\n  Energy: {p['energy_saved_kwh_year']:,.0f} kWh/yr\n"
            f"  Money: ${p['money_saved_year']:,.0f}/yr\n"
            f"\nENVIRONMENTAL (annual household):\n"
            f"  CO2 saved: {env['co2_saved_kg_year']:.0f} kg/yr\n"
            f"  Trees equiv: {env['trees_equiv']:.0f}  Miles equiv: {env['miles_equiv']:.0f}\n"
            f"\nROI / PAYBACK:\n"
            f"  CAPEX: ${roi['capex']:,}  OPEX: ${roi['opex']:,}/yr\n"
            f"  Payback: {roi['payback_years']:.1f} years  10yr net: ${roi['net_10yr']:,.0f}\n"
            f"\nBOM: Stall ${sum(i['total'] for i in BOM_STALL):,} | House ${sum(i['total'] for i in BOM_HOUSE):,}\n")
        iw2,ih2=520,720; ix=(w-iw2)//2; iy=50
        draw_panel(screen,ix,iy,iw2,ih2,"INFORMATION",font); draw_text(screen,it,ix+15,iy+40,font_sm,C_TEXT,16)

def _draw_bar(screen,x,y,w,h,color):
    """Draw a bar with gradient fill and 3D depth effect."""
    if h<=0 or w<=0: return
    # Gradient fill: top brighter, bottom darker
    for i in range(h):
        t=i/max(h,1)
        r=int(color[0]*(1.0-t*0.4)); g=int(color[1]*(1.0-t*0.4)); b=int(color[2]*(1.0-t*0.4))
        r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
        pygame.draw.line(screen,(r,g,b),(x,y+i),(x+w,y+i))
    # 3D depth side (right edge)
    depth=4
    dark=tuple(max(0,c-60) for c in color)
    pygame.draw.polygon(screen,dark,[(x+w,y),(x+w+depth,y+depth),(x+w+depth,y+h+depth),(x+w,y+h)])
    # 3D depth bottom
    pygame.draw.polygon(screen,tuple(max(0,c-40) for c in color),[(x,y+h),(x+w,y+h),(x+w+depth,y+h+depth),(x+depth,y+h+depth)])
    # Bright top edge
    pygame.draw.line(screen,tuple(min(255,c+50) for c in color),(x,y),(x+w,y),2)

def draw_sim_view(screen,w,h,model,font,font_sm,angle):
    draw_gradient_bg(screen,w,h)
    draw_panel(screen,0,0,w,40,font=font)
    screen.blit(font.render("ENDLESS SHOWER -- SAVINGS SIMULATION",True,C_ACCENT),(10,10))
    # Parameters
    draw_panel(screen,10,50,300,60,"SHOWER PARAMETERS",font); y=85
    screen.blit(font_sm.render(f"Duration: {model.shower_duration_min:.0f} min  (+/-)",True,C_TEXT),(20,y)); y+=18
    screen.blit(font_sm.render(f"Showers: {model.num_showers}  ([/])",True,C_TEXT),(20,y))
    s=model.savings(model.shower_duration_min,model.num_showers)
    # Per-session savings
    draw_panel(screen,10,120,400,280,"PER-SESSION SAVINGS",font); y=155
    rows=[("Water (Conventional)",f"{s['conventional']['water_gal']:.1f} gal",C_BAD),
          ("Water (Recirculating)",f"{s['recirc']['water_gal']:.1f} gal",C_GOOD),
          ("Water Saved",f"{s['water_saved_gal']:.1f} gal ({s['water_saved_pct']:.0f}%)",C_ACCENT),
          ("","",C_TEXT),("Hot Water Saved",f"{s['hot_water_saved_gal']:.1f} gal",C_GOOD),
          ("","",C_TEXT),("Energy (Conv.)",f"{s['conventional']['energy_kwh']:.2f} kWh",C_BAD),
          ("Energy (Recirc.)",f"{s['recirc']['energy_kwh']:.2f} kWh",C_WARN),
          ("Energy Saved",f"{s['energy_saved_kwh']:.2f} kWh ({s['energy_saved_pct']:.0f}%)",C_ACCENT),
          ("","",C_TEXT),("Cost (Conv.)",f"${s['conventional']['total_cost']:.2f}",C_BAD),
          ("Cost (Recirc.)",f"${s['recirc']['total_cost']:.2f}",C_WARN),
          ("Money Saved",f"${s['money_saved']:.2f} ({s['money_saved_pct']:.0f}%)",C_GOOD)]
    for label,val,color in rows:
        if label: screen.blit(font_sm.render(label,True,C_TEXT_DIM),(20,y))
        screen.blit(font_sm.render(val,True,color),(250,y)); y+=18
    # Energy breakdown
    draw_panel(screen,420,120,250,120,"ENERGY BREAKDOWN",font); y=155
    for l,v,c in [("Induction",f"{s['recirc']['kwh_heat']:.3f} kWh",C_HEATER),
                  ("Pump",f"{s['recirc']['kwh_pump']:.3f} kWh",C_PUMP),
                  ("UV",f"{s['recirc']['kwh_uv']:.3f} kWh",C_UV),
                  ("Total",f"{s['recirc']['energy_kwh']:.3f} kWh",C_TEXT)]:
        screen.blit(font_sm.render(l,True,C_TEXT_DIM),(430,y))
        screen.blit(font_sm.render(v,True,c),(580,y)); y+=18
    # Water breakdown
    draw_panel(screen,420,250,250,120,"WATER BREAKDOWN",font); y=285
    for l,v,c in [("Initial Fill",f"{s['recirc']['initial_fill']:.1f} gal",C_FRESH),
                  ("Makeup",f"{s['recirc']['makeup_gal']:.2f} gal",C_FRESH),
                  ("Backflush",f"{s['recirc']['backflush_gal']:.2f} gal",C_DRAIN),
                  ("Total Fresh",f"{s['recirc']['water_gal']:.1f} gal",C_TEXT),
                  ("Total Recirc",f"{s['recirc']['total_flow_gal']:.0f} gal",C_RECYCLED)]:
        screen.blit(font_sm.render(l,True,C_TEXT_DIM),(430,y))
        screen.blit(font_sm.render(v,True,c),(580,y)); y+=18
    # Annual projections
    draw_panel(screen,10,410,660,130,"ANNUAL PROJECTIONS",font); y=445
    a=model.annual_savings(4,30); p=model.public_house_savings(200,15)
    for l,v,c in [("Household (4/day, 30min):","",C_TEXT),
                  (f"  Water: {a['water_saved_gal_year']:,.0f} gal/yr",f"Hot: {a['hot_water_saved_gal_year']:,.0f} gal/yr",C_GOOD),
                  (f"  Energy: {a['energy_saved_kwh_year']:,.0f} kWh/yr",f"Money: ${a['money_saved_year']:,.0f}/yr",C_GOOD),
                  ("Public House (200/day, 15min):","",C_TEXT),
                  (f"  Water: {p['water_saved_gal_year']:,.0f} gal/yr",f"Hot: {p['hot_water_saved_gal_year']:,.0f} gal/yr",C_ACCENT),
                  (f"  Energy: {p['energy_saved_kwh_year']:,.0f} kWh/yr",f"Money: ${p['money_saved_year']:,.0f}/yr",C_ACCENT)]:
        screen.blit(font_sm.render(l,True,c),(20,y))
        if v: screen.blit(font_sm.render(v,True,c),(350,y))
        y+=18
    # Bar charts
    cx=690; cy=120; draw_panel(screen,cx,cy,250,170,"WATER (gal)",font)
    bw2=60; bg=20; mv=max(s['conventional']['water_gal'],s['recirc']['water_gal'],1)
    ct=cy+35; cb=cy+150; ch=cb-ct
    # Grid lines
    for gi in range(4):
        gy=ct+ch*gi//4
        pygame.draw.line(screen,C_PANEL_HI,(cx+10,gy),(cx+240,gy),1)
    bh1=int((s['conventional']['water_gal']/mv)*ch)
    _draw_bar(screen,cx+30,cb-bh1,bw2,bh1,C_BAD)
    screen.blit(font_sm.render(f"{s['conventional']['water_gal']:.0f}",True,C_TEXT),(cx+30,cb-bh1-16))
    screen.blit(font_sm.render("Conv.",True,C_TEXT_DIM),(cx+30,cb+5))
    bh2=int((s['recirc']['water_gal']/mv)*ch)
    _draw_bar(screen,cx+30+bw2+bg,cb-bh2,bw2,bh2,C_GOOD)
    screen.blit(font_sm.render(f"{s['recirc']['water_gal']:.0f}",True,C_TEXT),(cx+30+bw2+bg,cb-bh2-16))
    screen.blit(font_sm.render("Recirc.",True,C_TEXT_DIM),(cx+30+bw2+bg,cb+5))
    # Cost chart
    cy2=300; draw_panel(screen,cx,cy2,250,170,"COST ($)",font)
    mc=max(s['conventional']['total_cost'],s['recirc']['total_cost'],0.01)
    ct2=cy2+35; cb2=cy2+150; ch2=cb2-ct2
    for gi in range(4):
        gy=ct2+ch2*gi//4
        pygame.draw.line(screen,C_PANEL_HI,(cx+10,gy),(cx+240,gy),1)
    bh1=int((s['conventional']['total_cost']/mc)*ch2)
    _draw_bar(screen,cx+30,cb2-bh1,bw2,bh1,C_BAD)
    screen.blit(font_sm.render(f"${s['conventional']['total_cost']:.2f}",True,C_TEXT),(cx+30,cb2-bh1-16))
    screen.blit(font_sm.render("Conv.",True,C_TEXT_DIM),(cx+30,cb2+5))
    bh2=int((s['recirc']['total_cost']/mc)*ch2)
    _draw_bar(screen,cx+30+bw2+bg,cb2-bh2,bw2,bh2,C_GOOD)
    screen.blit(font_sm.render(f"${s['recirc']['total_cost']:.2f}",True,C_TEXT),(cx+30+bw2+bg,cb2-bh2-16))
    screen.blit(font_sm.render("Recirc.",True,C_TEXT_DIM),(cx+30+bw2+bg,cb2+5))
    # Environmental + ROI in SIM view
    env=model.environmental_impact(4,30)
    draw_panel(screen,690,480,250,130,"ENVIRONMENTAL (annual)",font); y=515
    screen.blit(font_sm.render(f"CO2 saved: {env['co2_saved_kg_year']:.0f} kg/yr",True,C_GOOD),(700,y)); y+=16
    screen.blit(font_sm.render(f"Trees equiv: {env['trees_equiv']:.0f}",True,C_GOOD),(700,y)); y+=16
    screen.blit(font_sm.render(f"Miles equiv: {env['miles_equiv']:.0f}",True,C_GOOD),(700,y)); y+=16
    screen.blit(font_sm.render(f"Water saved: {env['water_saved_gal_year']:,.0f} gal/yr",True,C_FRESH),(700,y))
    # Flow indicator
    fy=h-60; draw_panel(screen,10,fy,w-20,25,font=font_sm)
    fp=(angle*2)%1.0; bwt=w-40; segs=60
    for i in range(segs):
        st=(i/segs+fp)%1.0; sx2=20+int(st*bwt)
        intensity=0.3+0.7*(0.5+0.5*math.sin(st*math.pi*2))
        col=tuple(int(c*intensity) for c in C_WATER)
        pygame.draw.rect(screen,col,(sx2,fy+8,bwt//segs-1,10))
    screen.blit(font_sm.render("WATER RECYCLING ACTIVE -- 90% recovery per pass",True,C_GOOD),(20,fy+5))


# === SECTION 5b: ENGINEERING DIAGRAM VIEWS (P&ID, Electrical, Blueprint, BOM) ===

def draw_pid(screen,w,h,font,font_sm,angle,csm,sensors):
    """Piping & Instrumentation Diagram — 2D schematic with flow paths, valves, sensors."""
    draw_gradient_bg(screen,w,h)
    draw_panel(screen,0,0,w,40,font=font)
    screen.blit(font.render("ENDLESS SHOWER -- P&ID (Piping & Instrumentation Diagram)",True,C_ACCENT),(10,10))

    # Define node positions (x,y) on a grid
    cx,cy=w//2,h//2
    nodes={
        "showerhead":(cx,cy-250),
        "drain":(cx,cy-150),
        "buffer_tank":(cx-150,cy-50),
        "pre_filter":(cx-150,cy+30),
        "carbon":(cx-150,cy+80),
        "microfilter":(cx-150,cy+130),
        "ultrafilter":(cx-150,cy+180),
        "uv":(cx-150,cy+230),
        "pump":(cx+50,cy+100),
        "heater":(cx+50,cy+20),
        "heat_exchanger":(cx+200,cy-50),
        "fresh_inlet":(cx-300,cy-50),
        "overflow":(cx-300,cy+100),
        "showerhead_out":(cx,cy-250),
        # Backwash nodes
        "bw_inlet":(cx-80,cy+230),   # reverse flow enters at bottom (UV end)
        "bw_drain":(cx-80,cy+30),     # reverse flow exits at top (pre-filter end) to drain
        "bw_sewer":(cx-300,cy+200),   # backwash drain to sewer
        "chem_wash":(cx-220,cy+260),  # chemical wash reservoir
    }

    # Draw pipes (lines between nodes)
    pipe_color=C_RECYCLED
    pipe_hot=C_WATER_HOT
    pipe_fresh=C_FRESH
    pipe_drain=C_DRAIN
    pipe_bw=C_WARN  # backwash flow color (orange/warning)

    # Determine if backwash is active
    is_bw = csm.state == "BACKFLUSH"

    pipes=[
        ("showerhead","drain",pipe_drain,"Drain"),
        ("drain","buffer_tank",pipe_drain,""),
        ("buffer_tank","pre_filter",pipe_color,""),
        ("pre_filter","carbon",pipe_color,""),
        ("carbon","microfilter",pipe_color,""),
        ("microfilter","ultrafilter",pipe_color,""),
        ("ultrafilter","uv",pipe_color,""),
        ("uv","pump",pipe_color,""),
        ("pump","heat_exchanger",pipe_color,""),
        ("heat_exchanger","heater",pipe_color,""),
        ("heater","showerhead",pipe_hot,"Hot (Insulated)"),
        ("fresh_inlet","buffer_tank",pipe_fresh,"Fresh Makeup"),
        ("buffer_tank","overflow",pipe_drain,"Overflow to Sewer"),
        # Backwash reverse flow path
        ("pump","bw_inlet",pipe_bw,"BW Reverse In"),
        ("bw_inlet","uv",pipe_bw,""),  # reverse: enters at UV end (bottom of filter)
        ("bw_drain","bw_sewer",pipe_bw,"BW Drain to Sewer"),
        ("bw_drain","pre_filter",pipe_bw,""),  # reverse: exits at pre-filter end (top)
        # Chemical wash feed
        ("chem_wash","bw_inlet",pipe_bw,"Chem Wash Feed"),
    ]

    for n1,n2,col,label in pipes:
        p1=nodes[n1]; p2=nodes[n2]
        # Backwash pipes: dim when not in backwash, bright when active
        is_bw_pipe = col == pipe_bw
        if is_bw_pipe and not is_bw:
            # Dim/dashed backwash pipes when inactive
            dim_col=tuple(int(c*0.25) for c in col)
            pygame.draw.line(screen,dim_col,p1,p2,2)
        else:
            # Pipe glow (wider, darker line behind)
            glow_col=tuple(int(c*0.4) for c in col)
            pygame.draw.line(screen,glow_col,p1,p2,7)
            # Main pipe
            pygame.draw.line(screen,col,p1,p2,3)
        # Flow animation dots with trail (3 dots)
        # Only animate backwash pipes during backwash, normal pipes during non-backwash
        should_animate = (is_bw_pipe and is_bw) or (not is_bw_pipe and not is_bw)
        if should_animate:
            for di in range(3):
                flow_t=(angle*0.8+di*0.15)%1.0
                if is_bw_pipe:
                    flow_t=1.0-flow_t  # reverse direction for backwash
                fx=p1[0]+(p2[0]-p1[0])*flow_t
                fy=p1[1]+(p2[1]-p1[1])*flow_t
                dot_alpha=1.0-di*0.3
                dot_col=tuple(int(c*dot_alpha) for c in (C_WARN if is_bw_pipe else C_FLOW_ARROW))
                dot_r=4-di
                pygame.draw.circle(screen,dot_col,(int(fx),int(fy)),max(1,dot_r))
        if label:
            mx,my=(p1[0]+p2[0])//2,(p1[1]+p2[1])//2
            lbl_col = C_WARN if is_bw_pipe else C_TEXT_DIM
            screen.blit(font_sm.render(label,True,lbl_col),(mx+5,my-15))

    # Draw valves (solenoid - triangle symbols)
    valve_positions=[
        ("fresh_inlet","buffer_tank",0.3,"SV-1 Fresh"),
        ("buffer_tank","overflow",0.5,"SV-2 Overflow"),
        ("uv","pump",0.5,"SV-3 Recirc"),
        ("heater","showerhead",0.3,"SV-4 Hot"),
        ("drain","buffer_tank",0.5,"SV-5 Drain"),
        # Backwash reversing valves
        ("pump","bw_inlet",0.5,"SV-BW1 Rev"),
        ("bw_drain","bw_sewer",0.5,"SV-BW2 Drain"),
        ("chem_wash","bw_inlet",0.5,"SV-BW3 Chem"),
    ]
    for n1,n2,t,label in valve_positions:
        p1=nodes[n1]; p2=nodes[n2]
        vx=p1[0]+(p2[0]-p1[0])*t; vy=p1[1]+(p2[1]-p1[1])*t
        # Glow background
        pygame.draw.circle(screen,tuple(int(c*0.3) for c in C_WARN),(int(vx),int(vy)),12)
        # Valve symbol: two triangles pointing at each other
        pygame.draw.polygon(screen,C_WARN,[(vx-8,vy-6),(vx,vy),(vx-8,vy+6)])
        pygame.draw.polygon(screen,C_WARN,[(vx+8,vy-6),(vx,vy),(vx+8,vy+6)])
        # Bright center dot
        pygame.draw.circle(screen,tuple(min(255,c+50) for c in C_WARN),(int(vx),int(vy)),2)
        screen.blit(font_sm.render(label,True,C_WARN),(vx+12,vy-8))

    # Draw sensors (circle with tag)
    sensor_positions=[
        ("buffer_tank","pre_filter",0.5,"LT","Level"),
        ("pre_filter","carbon",0.5,"TU","Turbidity"),
        ("carbon","microfilter",0.5,"CT","Conductivity"),
        ("ultrafilter","uv",0.5,"TT","Temp"),
        ("pump","heat_exchanger",0.5,"FT","Flow"),
        ("heater","showerhead",0.3,"PT","Pressure"),
    ]
    for n1,n2,t,tag,label in sensor_positions:
        p1=nodes[n1]; p2=nodes[n2]
        sx=p1[0]+(p2[0]-p1[0])*t; sy=p1[1]+(p2[1]-p1[1])*t
        # Pulsing glow ring
        pulse=0.5+0.5*math.sin(angle*4)
        glow_r=int(14+pulse*3)
        glow_col=tuple(int(c*0.3) for c in C_ACCENT)
        pygame.draw.circle(screen,glow_col,(int(sx),int(sy)),glow_r)
        pygame.draw.circle(screen,C_PANEL,(int(sx),int(sy)),12)
        pygame.draw.circle(screen,C_ACCENT,(int(sx),int(sy)),12,2)
        screen.blit(font_sm.render(tag,True,C_ACCENT),(sx-7,sy-6))
        screen.blit(font_sm.render(label,True,C_TEXT_DIM),(sx+14,sy-6))

    # Draw equipment boxes
    equip=[
        ("showerhead","Showerhead\n4.5 GPM",C_SHOWERHEAD),
        ("drain","Drain Grate",C_DRAIN_GRATE),
        ("buffer_tank","Buffer Tank\n1.5 gal HDPE",C_TANK),
        ("pre_filter","Pre-filter\n50um Mesh",C_FILTER),
        ("carbon","Activated\nCarbon",C_FILTER),
        ("microfilter","Microfilter\n0.1um Mesh",C_FILTER),
        ("ultrafilter","Ultrafilter\n0.02um Mesh",C_FILTER),
        ("uv","UV Sterilizer\n254nm",C_UV),
        ("pump","Pump\nVFD 250W",C_PUMP),
        ("heater","Induction\nHeater 1.8kW",C_HEATER),
        ("heat_exchanger","Heat\nExchanger",C_WARN),
        ("fresh_inlet","Fresh Water\nInlet + Backflow\nPreventer",C_FRESH),
        ("overflow","Overflow\nto Sewer",C_DRAIN),
        # Backwash equipment
        ("bw_inlet","BW Inlet\n3-Way Valve\n(Reverse)",C_WARN),
        ("bw_drain","BW Drain\n3-Way Valve\n(Reverse)",C_WARN),
        ("bw_sewer","BW to\nSewer",C_DRAIN),
        ("chem_wash","Chem Wash\nReservoir\n50ml",C_WARN),
    ]
    for name,label,col in equip:
        x,y=nodes[name]
        bw,bh=90,40
        # Gradient fill
        for gi in range(bh):
            t=gi/bh
            r=int(col[0]*(1.0-t*0.3)); g=int(col[1]*(1.0-t*0.3)); b=int(col[2]*(1.0-t*0.3))
            r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
            pygame.draw.line(screen,(r,g,b),(x-bw//2,y-bh//2+gi),(x+bw//2,y-bh//2+gi))
        pygame.draw.rect(screen,C_PANEL_HI,(x-bw//2,y-bh//2,bw,bh),1)
        # Bright top edge
        pygame.draw.line(screen,tuple(min(255,c+40) for c in col),(x-bw//2,y-bh//2),(x+bw//2,y-bh//2),2)
        for i,line in enumerate(label.split("\n")):
            screen.blit(font_sm.render(line,True,C_TEXT),(x-bw//2+4,y-bh//2+3+i*12))

    # State indicator
    draw_panel(screen,w-280,50,270,160,"CONTROL STATE",font); y=85
    sc=csm.state_color()
    pygame.draw.rect(screen,sc,(w-270,y,250,30))
    screen.blit(font.render(f"STATE: {csm.state}",True,C_TEXT if csm.state!='RECIRC' else (0,0,0)),(w-260,y+5))
    y+=40
    screen.blit(font_sm.render(f"Time in state: {csm.state_time:.1f}s",True,C_TEXT),(w-270,y)); y+=16
    screen.blit(font_sm.render(f"Cycles: {csm.cycle_count}  Users: {csm.user_count}",True,C_TEXT),(w-270,y)); y+=16
    screen.blit(font_sm.render(f"Backflushes: {csm.backflush_count}  Purges: {csm.purge_count}",True,C_TEXT),(w-270,y)); y+=16
    if csm.state=="BACKFLUSH":
        bw_pct=csm.state_time/FILTRATION["backwash_duration_s"]*100
        screen.blit(font_sm.render(f"BW Progress: {bw_pct:.0f}%  Drained: {csm.backwash_gal_drained:.2f}gal",True,C_WARN),(w-270,y)); y+=16
        chem_status="CHEM WASH ACTIVE" if csm.chemical_wash_active else "Reverse flush"
        chem_col=C_WARN if csm.chemical_wash_active else C_TEXT_DIM
        screen.blit(font_sm.render(chem_status,True,chem_col),(w-270,y))

    # Legend
    draw_panel(screen,10,h-220,250,190,"LEGEND",font); y=h-185
    for col,label in [(C_RECYCLED,"Recycled Water (Purple Pipe)"),(C_FRESH,"Fresh Water"),
                      (C_WATER_HOT,"Heated Water"),(C_DRAIN,"Drain/Sewer"),
                      (C_WARN,"Solenoid Valve / Backwash"),(C_ACCENT,"Sensor")]:
        # Gradient swatch
        for si in range(12):
            t=si/12
            r=int(col[0]*(1.0-t*0.3)); g=int(col[1]*(1.0-t*0.3)); b=int(col[2]*(1.0-t*0.3))
            r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
            pygame.draw.line(screen,(r,g,b),(20,y+si),(36,y+si))
        pygame.draw.rect(screen,C_PANEL_HI,(20,y,16,12),1)
        screen.blit(font_sm.render(label,True,C_TEXT),(42,y+1)); y+=20

    draw_title_block(screen,w,h,font,font_sm,"P&ID")


def draw_electrical(screen,w,h,font,font_sm,angle,csm):
    """Electrical schematic for pump, heater, UV, sensors, and control panel."""
    draw_gradient_bg(screen,w,h)
    draw_panel(screen,0,0,w,40,font=font)
    screen.blit(font.render("ENDLESS SHOWER -- Electrical Schematic",True,C_ACCENT),(10,10))

    # Main panel
    mx,my=150,h//2
    draw_panel(screen,mx-60,my-100,120,200,"MAIN PANEL\n240V/120V",font)
    pygame.draw.rect(screen,C_ACCENT,(mx-60,my-100,120,200),2)

    # Branch circuits
    circuits=ELECTRICAL["circuits"]
    for i,c in enumerate(circuits):
        cy=my-80+i*40
        # Breaker with gradient fill
        for bi in range(16):
            t=bi/16
            r=int(C_WARN[0]*(1.0-t*0.3)); g=int(C_WARN[1]*(1.0-t*0.3)); b=int(C_WARN[2]*(1.0-t*0.3))
            r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
            pygame.draw.line(screen,(r,g,b),(mx-20,cy-8+bi),(mx+20,cy-8+bi))
        pygame.draw.rect(screen,C_PANEL_HI,(mx-20,cy-8,40,16),1)
        screen.blit(font_sm.render(f"{c['breaker_a']}A",True,(0,0,0)),(mx-15,cy-6))
        # Wire to load with animated current flow
        lx=mx+200; ly=cy
        pygame.draw.line(screen,C_PANEL_HI,(mx+20,cy),(lx-40,cy),1)
        pygame.draw.line(screen,C_ACCENT,(mx+20,cy),(lx-40,cy),2)
        # Animated current flow dots
        name_short=c["name"].split()[0]
        active_now = (name_short=="Pump" and csm.state in ("RECIRC","FRESH","BACKFLUSH")) or \
                     (name_short=="Heater" and csm.state in ("RECIRC",)) or \
                     (name_short=="UV" and csm.state in ("RECIRC","DISINFECT")) or \
                     (name_short=="Sensor" and csm.state!="STANDBY") or \
                     (name_short=="Valve" and csm.state in ("FRESH","BACKFLUSH","PURGE"))
        if active_now:
            flow_t=(angle*3+i*0.2)%1.0
            fdx=mx+20+(lx-40-mx-20)*flow_t
            pygame.draw.circle(screen,C_FLOW_ARROW,(int(fdx),cy),3)
        # GFCI indicator
        if any(g in c["name"] for g in ELECTRICAL["gfcis"]):
            pygame.draw.circle(screen,C_GOOD,(mx+60,cy),6,2)
            screen.blit(font_sm.render("GFCI",True,C_GOOD),(mx+68,cy-6))
        # Load box with gradient fill
        load_col={"Pump":C_PUMP,"Heater":C_HEATER,"UV":C_UV}.get(name_short,C_PANEL_HI)
        for li in range(30):
            t=li/30
            r=int(load_col[0]*(1.0-t*0.3)); g=int(load_col[1]*(1.0-t*0.3)); b=int(load_col[2]*(1.0-t*0.3))
            r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
            pygame.draw.line(screen,(r,g,b),(lx-40,ly-15+li),(lx+80,ly-15+li))
        pygame.draw.rect(screen,C_TEXT,(lx-40,ly-15,120,30),1)
        # Bright top edge
        pygame.draw.line(screen,tuple(min(255,c+40) for c in load_col),(lx-40,ly-15),(lx+80,ly-15),2)
        screen.blit(font_sm.render(c["name"],True,C_TEXT),(lx-35,ly-10))
        screen.blit(font_sm.render(f"{c['voltage']}V {c['load_w']}W AWG{c['wire_awg']}",True,C_TEXT_DIM),(lx-35,ly+2))

    # Control panel
    cpx=w-250; cpw=230
    draw_panel(screen,cpx,80,230,h-200,"CONTROL PANEL",font)
    y=120
    screen.blit(font_sm.render(f"Main: {ELECTRICAL['main_panel_v']}V",True,C_TEXT),(cpx+10,y)); y+=18
    screen.blit(font_sm.render(f"Branch: {ELECTRICAL['branch_v']}V",True,C_TEXT),(cpx+10,y)); y+=18
    screen.blit(font_sm.render(f"Ground: {ELECTRICAL['ground'][:30]}...",True,C_TEXT_DIM),(cpx+10,y)); y+=25
    screen.blit(font_sm.render(f"Disconnect: {ELECTRICAL['disconnect'][:25]}...",True,C_TEXT_DIM),(cpx+10,y)); y+=25

    # Live power indicators
    screen.blit(font_sm.render("LIVE POWER:",True,C_ACCENT),(cpx+10,y)); y+=20
    for c in circuits:
        name=c["name"].split()[0]
        active = (name=="Pump" and csm.state in ("RECIRC","FRESH","BACKFLUSH")) or \
                 (name=="Heater" and csm.state in ("RECIRC",)) or \
                 (name=="UV" and csm.state in ("RECIRC","DISINFECT")) or \
                 (name=="Sensor" and csm.state!="STANDBY") or \
                 (name=="Valve" and csm.state in ("FRESH","BACKFLUSH","PURGE"))
        col=C_GOOD if active else C_TEXT_DIM
        # Pulsing glow for active indicators
        if active:
            pulse=0.5+0.5*math.sin(angle*4)
            glow_r=int(7+pulse*3)
            pygame.draw.circle(screen,tuple(int(c*0.3) for c in col),(cpx+20,y+6),glow_r)
        pygame.draw.circle(screen,col,(cpx+20,y+6),5)
        screen.blit(font_sm.render(f"{c['name']}: {c['load_w']}W {'ON' if active else 'OFF'}",True,col),(cpx+35,y))
        y+=18

    # Total power draw
    total_w=sum(c["load_w"] for c in circuits if (
        (c["name"].startswith("Pump") and csm.state in ("RECIRC","FRESH","BACKFLUSH")) or
        (c["name"].startswith("Heater") and csm.state=="RECIRC") or
        (c["name"].startswith("UV") and csm.state in ("RECIRC","DISINFECT")) or
        (c["name"].startswith("Sensor") and csm.state!="STANDBY") or
        (c["name"].startswith("Valve") and csm.state in ("FRESH","BACKFLUSH","PURGE"))
    ))
    y+=10
    screen.blit(font.render(f"Total Draw: {total_w}W",True,C_GOOD),(cpx+10,y))

    draw_title_block(screen,w,h,font,font_sm,"ELECTRICAL")


def draw_blueprint(screen,w,h,font,font_sm,angle,mode_name):
    """2D orthographic blueprint — multi-view (front, top, side) with dimensions."""
    draw_gradient_bg(screen,w,h)
    draw_panel(screen,0,0,w,40,font=font)
    screen.blit(font.render(f"ENDLESS SHOWER -- Engineering Blueprint [{mode_name}]  (Multi-View)",True,C_ACCENT),(10,10))

    # Blueprint background
    bx,by=60,60; bw,bh=w-120,h-180
    pygame.draw.rect(screen,(10,30,60),(bx,by,bw,bh))
    # Grid lines (major + minor)
    for gx in range(bx,bx+bw,20):
        col=(20,50,80) if (gx-bx)%80==0 else (15,35,60)
        pygame.draw.line(screen,col,(gx,by),(gx,by+bh),1)
    for gy in range(by,by+bh,20):
        col=(20,50,80) if (gy-by)%80==0 else (15,35,60)
        pygame.draw.line(screen,col,(bx,gy),(bx+bw,gy),1)
    # Border
    pygame.draw.rect(screen,C_PANEL_HI,(bx,by,bw,bh),2)

    if mode_name in ("STALL","TUB"):
        # Three views: front (left), top (top-right), side (bottom-right)
        vw=bw//2-20; vh=bh//2-20
        # Front cross-section (left half, full height)
        fx,fy=bx+10,by+10; fw,fh=bw//2-20,bh-20
        _draw_stall_front(screen,fx,fy,fw,fh,font,font_sm,mode_name,angle)
        # Top plan (top-right)
        tx,ty=bx+bw//2+10,by+10; tw2,th2=bw//2-20,bh//2-20
        _draw_stall_top(screen,tx,ty,tw2,th2,font,font_sm,mode_name)
        # Side elevation (bottom-right)
        sx2,sy2=bx+bw//2+10,by+bh//2+10; sw2,sh2=bw//2-20,bh//2-20
        _draw_stall_side(screen,sx2,sy2,sw2,sh2,font,font_sm,mode_name)
        # View labels
        screen.blit(font_sm.render("FRONT CROSS-SECTION (A-A)",True,C_ACCENT),(fx+5,fy+5))
        screen.blit(font_sm.render("TOP PLAN VIEW",True,C_ACCENT),(tx+5,ty+5))
        screen.blit(font_sm.render("SIDE ELEVATION (B-B)",True,C_ACCENT),(sx2+5,sy2+5))
    else:
        _draw_house_blueprint(screen,bx,by,bw,bh,font,font_sm)

    draw_title_block(screen,w,h,font,font_sm,f"BLUEPRINT-{mode_name}")


def _draw_section_hatch(screen,x,y,w2,h2,spacing=8,color=(40,60,90)):
    """Draw 45-degree section hatching lines."""
    for i in range(-h2,w2+h2,spacing):
        x1=max(x,x+i); y1=y+max(0,-i)
        x2=min(x+w2,x+i+h2); y2=y+min(h2,h2-(i+h2-w2 if i+h2>w2 else 0))
        if i<0: y1=y-i; x1=x
        if i+h2>w2: y2=y+(w2-i); x2=x+w2
        if x1<x2 and y1<y2:
            pygame.draw.line(screen,color,(x1,y1),(x2,y2),1)

def _draw_stall_front(screen,bx,by,bw,bh,font,font_sm,mode_name,angle):
    """Front cross-section view of stall/tub."""
    cx=bx+bw//2; cy=by+bh//2
    is_tub=mode_name=="TUB"
    tw=200 if not is_tub else 300; th=50 if not is_tub else 180
    # Enclosure with gradient glass effect
    ex=cx-tw//2; ey=cy-200; eh=350
    # Glass gradient fill
    for gi in range(eh):
        t=gi/eh
        r=int(C_GLASS[0]*(0.15+0.1*(1-t))); g=int(C_GLASS[1]*(0.15+0.1*(1-t))); b=int(C_GLASS[2]*(0.15+0.1*(1-t)))
        r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
        pygame.draw.line(screen,(r,g,b),(ex+2,ey+gi),(ex+tw-2,ey+gi))
    pygame.draw.rect(screen,C_GLASS,(ex,ey,tw,eh),2)
    # Section hatching on walls
    _draw_section_hatch(screen,ex,ey,8,eh,6,(60,100,120))
    _draw_section_hatch(screen,ex+tw-8,ey,8,eh,6,(60,100,120))
    # Showerhead with detail
    pygame.draw.polygon(screen,C_CHROME,[(cx-30,ey+10),(cx+30,ey+10),(cx+20,ey+25),(cx-20,ey+25)])
    pygame.draw.line(screen,tuple(min(255,c+40) for c in C_CHROME),(cx-30,ey+10),(cx+30,ey+10),2)
    screen.blit(font_sm.render("Showerhead 4.5GPM",True,C_ACCENT),(cx+35,ey+12))
    # Water spray with animated droplets
    for i in range(8):
        sx=cx-50+i*14
        sway=math.sin(angle*3+i*0.5)*5
        pygame.draw.line(screen,C_WATER,(sx,ey+25),(sx+sway,cy-50),1)
        # Droplet at bottom of spray line
        dz=cy-50+((angle*4+i*0.3)%1.0)*30
        if dz<cy-20:
            pygame.draw.circle(screen,C_FRESH,(int(sx+sway),int(dz)),2)
    # Pan/tub
    pygame.draw.rect(screen,C_TANK,(cx-tw//2,cy-25,tw,th),2)
    _draw_section_hatch(screen,cx-tw//2,cy-25,tw,th,6,(80,90,100))
    screen.blit(font_sm.render("Pan" if not is_tub else "Tub 45gal",True,C_TEXT),(cx-tw//2+5,cy-20))
    # Drain
    pygame.draw.rect(screen,C_DRAIN_GRATE,(cx-20,cy-25,40,15))
    screen.blit(font_sm.render("Drain",True,C_TEXT_DIM),(cx+25,cy-22))
    # Buffer tank
    btw=120; bth=60
    pygame.draw.rect(screen,C_TANK,(cx-btw//2,cy+50,btw,bth),2)
    _draw_section_hatch(screen,cx-btw//2,cy+50,btw,bth,6,(80,90,100))
    screen.blit(font_sm.render("Buffer Tank 1.5gal",True,C_TEXT),(cx-btw//2+5,cy+55))
    wl=40+5*math.sin(angle*2)
    # Gradient water fill
    for wi in range(int(wl)):
        t=wi/max(wl,1)
        r=int(C_RECYCLED[0]*(1.0-t*0.3)); g=int(C_RECYCLED[1]*(1.0-t*0.3)); b=int(C_RECYCLED[2]*(1.0-t*0.3))
        r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
        pygame.draw.line(screen,(r,g,b),(cx-btw//2+3,cy+50+bth-wl+wi),(cx+btw//2-3,cy+50+bth-wl+wi))
    # Water surface line
    pygame.draw.line(screen,C_FRESH,(cx-btw//2+3,cy+50+bth-wl),(cx+btw//2-3,cy+50+bth-wl),1)
    # Filter tube with gradient stages
    fx=cx+100; fy=cy+30; fh=200; fw=30
    pygame.draw.rect(screen,C_FILTER,(fx,fy,fw,fh),2)
    sh=fh//5; cols=[C_FILTER,(100,80,50),(80,120,100),(60,100,140),C_UV]
    for i in range(5):
        # Gradient fill per stage
        for si in range(sh-4):
            t=si/(sh-4)
            r=int(cols[i][0]*(1.0-t*0.3)); g=int(cols[i][1]*(1.0-t*0.3)); b=int(cols[i][2]*(1.0-t*0.3))
            r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
            pygame.draw.line(screen,(r,g,b),(fx+2,fy+i*sh+2+si),(fx+fw-2,fy+i*sh+2+si))
    # UV glow at top stage
    glow=0.5+0.5*math.sin(angle*4)
    uv_glow=tuple(int(c*glow*0.5+30) for c in C_UV_GLOW)
    pygame.draw.rect(screen,uv_glow,(fx+2,fy+4*sh+2,fw-4,sh-4))
    screen.blit(font_sm.render("5-stage\nFilter",True,C_TEXT),(fx+fw+5,fy+60))
    # Pump + Heater
    pygame.draw.rect(screen,C_PUMP,(cx-160,cy+80,40,40),2)
    screen.blit(font_sm.render("Pump",True,C_TEXT),(cx-160,cy+122))
    pygame.draw.rect(screen,C_HEATER,(cx-160,cy+30,40,50),2)
    screen.blit(font_sm.render("Ind.\nHeater",True,C_TEXT),(cx-220,cy+35))
    # Heat exchanger
    pygame.draw.rect(screen,C_PIPE_INSUL,(cx-220,cy+130,50,40),2)
    screen.blit(font_sm.render("HX",True,C_TEXT_DIM),(cx-210,cy+140))
    # Pipes with arrows and animated flow
    for p1,p2,col in [
        ((cx,cy-10),(cx,cy+50),C_DRAIN),((cx+btw//2,cy+80),(fx,fy+fh//2),C_RECYCLED),
        ((fx+fw,fy+fh//2),(cx-160+40,cy+100),C_RECYCLED),((cx-160,cy+80),(cx-160,cy+55),C_RECYCLED),
        ((cx-160,cy+30),(cx-tw//2,cy-100),C_WATER_HOT),
    ]:
        pygame.draw.line(screen,col,p1,p2,2)
        dx=p2[0]-p1[0]; dy=p2[1]-p1[1]; d=max(1,(dx**2+dy**2)**0.5)
        ax,ay=p2[0]-8*dx/d,p2[1]-8*dy/d
        pygame.draw.polygon(screen,col,[p2,(ax-3*dy/d,ay+3*dx/d),(ax+3*dy/d,ay-3*dx/d)])
        # Animated flow dot
        ft=(angle*1.5)%1.0
        fdx=p1[0]+dx*ft; fdy=p1[1]+dy*ft
        pygame.draw.circle(screen,C_FLOW_ARROW,(int(fdx),int(fdy)),3)
    # Dimensions
    screen.blit(font_sm.render(f"{tw}mm",True,C_WARN),(cx-tw//2,ey-15))
    screen.blit(font_sm.render(f"{eh}mm",True,C_WARN),(cx+tw//2+5,ey+eh//2))
    screen.blit(font_sm.render("PURPLE = RECYCLED",True,C_RECYCLED),(bx+10,by+bh-20))

def _draw_stall_top(screen,bx,by,bw,bh,font,font_sm,mode_name):
    """Top plan view of stall/tub."""
    cx=bx+bw//2; cy=by+bh//2
    is_tub=mode_name=="TUB"
    pw=180 if not is_tub else 260; pd=180 if not is_tub else 160
    # Pan outline
    pygame.draw.rect(screen,C_TANK,(cx-pw//2,cy-pd//2,pw,pd),2)
    _draw_section_hatch(screen,cx-pw//2,cy-pd//2,pw,pd,10,(50,60,75))
    # Glass walls (top view = lines)
    pygame.draw.line(screen,C_GLASS,(cx-pw//2,cy-pd//2),(cx+pw//2,cy-pd//2),2)
    pygame.draw.line(screen,C_GLASS,(cx-pw//2,cy-pd//2),(cx-pw//2,cy+pd//2),2)
    pygame.draw.line(screen,C_GLASS,(cx+pw//2,cy-pd//2),(cx+pw//2,cy+pd//2),2)
    # Drain center
    pygame.draw.circle(screen,C_DRAIN_GRATE,(cx,cy),15,2)
    screen.blit(font_sm.render("Drain",True,C_TEXT_DIM),(cx+18,cy-8))
    # Showerhead spray area (dashed circle)
    for i in range(0,360,15):
        a1=math.radians(i); a2=math.radians(i+8)
        pygame.draw.line(screen,C_WATER,
            (cx+40*math.cos(a1),cy+40*math.sin(a1)),
            (cx+40*math.cos(a2),cy+40*math.sin(a2)),1)
    # Buffer tank (below, shown as rectangle)
    pygame.draw.rect(screen,C_TANK,(cx-40,cy+pd//2+10,80,30),2)
    screen.blit(font_sm.render("Buffer Tank",True,C_TEXT_DIM),(cx-35,cy+pd//2+15))
    # Filter tube (circle, top view)
    pygame.draw.circle(screen,C_FILTER,(cx+pw//2+30,cy+30),18,2)
    screen.blit(font_sm.render("Filter",True,C_TEXT),(cx+pw//2+15,cy+55))
    # Pump
    pygame.draw.circle(screen,C_PUMP,(cx-pw//2-30,cy+30),15,2)
    screen.blit(font_sm.render("Pump",True,C_TEXT),(cx-pw//2-45,cy+50))
    # Dimensions
    screen.blit(font_sm.render(f"{pw}mm",True,C_WARN),(cx-pw//2,cy-pd//2-15))
    screen.blit(font_sm.render(f"{pd}mm",True,C_WARN),(cx+pw//2+5,cy))

def _draw_stall_side(screen,bx,by,bw,bh,font,font_sm,mode_name):
    """Side elevation view of stall/tub."""
    cx=bx+bw//2; cy=by+bh//2
    is_tub=mode_name=="TUB"
    sh=350; sw=180 if not is_tub else 260
    # Enclosure
    pygame.draw.rect(screen,C_GLASS,(cx-sw//2,cy-sh//2,sw,sh),2)
    # Showerhead
    pygame.draw.polygon(screen,C_SHOWERHEAD,[(cx-25,cy-sh//2+10),(cx+25,cy-sh//2+10),(cx+15,cy-sh//2+25),(cx-15,cy-sh//2+25)])
    # Pan base
    pygame.draw.rect(screen,C_TANK,(cx-sw//2-20,cy+sh//2-20,sw+40,20),2)
    _draw_section_hatch(screen,cx-sw//2-20,cy+sh//2-20,sw+40,20,6,(80,90,100))
    # Buffer tank
    pygame.draw.rect(screen,C_TANK,(cx-50,cy+sh//2+5,100,40),2)
    screen.blit(font_sm.render("Buffer Tank",True,C_TEXT_DIM),(cx-45,cy+sh//2+10))
    # Filter + pump + heater (side view)
    pygame.draw.rect(screen,C_FILTER,(cx+sw//2+10,cy-sh//2+50,25,150),2)
    screen.blit(font_sm.render("Filter",True,C_TEXT),(cx+sw//2+38,cy-sh//2+100))
    pygame.draw.rect(screen,C_PUMP,(cx-sw//2-50,cy+10,30,30),2)
    screen.blit(font_sm.render("Pump",True,C_TEXT_DIM),(cx-sw//2-50,cy+42))
    pygame.draw.rect(screen,C_HEATER,(cx-sw//2-50,cy-50,30,40),2)
    screen.blit(font_sm.render("Heater",True,C_TEXT_DIM),(cx-sw//2-50,cy-60))
    # Pipes
    pygame.draw.line(screen,C_RECYCLED,(cx,cy+sh//2),(cx-50,cy+25),2)
    pygame.draw.line(screen,C_WATER_HOT,(cx-sw//2-20,cy-30),(cx,cy-sh//2+25),2)
    # Dimensions
    screen.blit(font_sm.render(f"{sh}mm",True,C_WARN),(cx+sw//2+5,cy))
    screen.blit(font_sm.render(f"{sw}mm",True,C_WARN),(cx-sw//2,cy+sh//2+5))


def _draw_house_blueprint(screen,bx,by,bw,bh,font,font_sm):
    """Draw public shower house floor plan."""
    cx=bx+bw//2; cy=by+bh//2
    # Building outline
    pygame.draw.rect(screen,C_BUILDING,(bx+50,by+50,bw-100,bh-100),2)
    screen.blit(font_sm.render("18m x 12m Public Shower House",True,C_ACCENT),(bx+60,by+60))
    # Stalls (two rows)
    for row in range(2):
        ry=by+100+row*180
        for i in range(6):
            sx=bx+80+i*100
            pygame.draw.rect(screen,C_STALL_WALL,(sx,ry,80,120),1)
            if i==0 and row==0:
                screen.blit(font_sm.render("Stall",True,C_TEXT_DIM),(sx+15,ry+50))
    # Central treatment room
    pygame.draw.rect(screen,C_FILTER,(cx-100,by+bh-180,200,100),2)
    screen.blit(font_sm.render("Treatment Room\n(Skid + Eq Tank)",True,C_TEXT),(cx-60,by+bh-160))
    # Eq tank
    pygame.draw.circle(screen,C_TANK,(cx,by+bh-130),25,2)
    screen.blit(font_sm.render("Eq Tank\n1500gal",True,C_TEXT),(cx+30,by+bh-140))
    # Manifold line
    pygame.draw.line(screen,C_RECYCLED,(bx+60,by+80),(bx+bw-60,by+80),3)
    screen.blit(font_sm.render("3\" Distribution Manifold (Purple)",True,C_RECYCLED),(bx+70,by+65))
    # Risers
    for row in range(2):
        ry=by+100+row*180
        for i in range(6):
            sx=bx+80+i*100+40
            pygame.draw.line(screen,C_PIPE,(sx,by+80),(sx,ry),1)
    # Signage
    screen.blit(font_sm.render("[RECYCLED WATER - NON-POTABLE]",True,C_RECYCLED),(bx+80,by+bh-30))
    # Entry
    pygame.draw.line(screen,C_FLOOR,(bx+50,cy+50),(bx+50,cy+100),5)
    screen.blit(font_sm.render("ENTRY",True,C_TEXT_DIM),(bx+55,cy+60))
    # Dimensions
    screen.blit(font_sm.render("18,000mm",True,C_WARN),(cx-30,by+40))
    screen.blit(font_sm.render("12,000mm",True,C_WARN),(bx+20,cy))


def draw_bom_view(screen,w,h,font,font_sm,mode_name):
    """Bill of Materials display."""
    draw_gradient_bg(screen,w,h)
    draw_panel(screen,0,0,w,40,font=font)
    screen.blit(font.render(f"ENDLESS SHOWER -- Bill of Materials [{mode_name}]",True,C_ACCENT),(10,10))

    bom = BOM_HOUSE if mode_name=="HOUSE" else BOM_STALL
    title = "PUBLIC SHOWER HOUSE (12-stall)" if mode_name=="HOUSE" else "SINGLE STALL UNIT"

    draw_panel(screen,20,55,w-40,h-200,f"BOM: {title}",font)
    y=90
    # Header
    screen.blit(font_sm.render("ITEM",True,C_ACCENT),(40,y))
    screen.blit(font_sm.render("QTY",True,C_ACCENT),(w//2-80,y))
    screen.blit(font_sm.render("UNIT $",True,C_ACCENT),(w//2-20,y))
    screen.blit(font_sm.render("TOTAL $",True,C_ACCENT),(w//2+80,y))
    y+=20; pygame.draw.line(screen,C_PANEL_HI,(40,y),(w-60,y)); y+=10

    grand_total=0
    for item in bom:
        screen.blit(font_sm.render(item["item"],True,C_TEXT),(40,y))
        screen.blit(font_sm.render(str(item["qty"]),True,C_TEXT),(w//2-80,y))
        screen.blit(font_sm.render(f"${item['unit_cost']}",True,C_TEXT),(w//2-20,y))
        screen.blit(font_sm.render(f"${item['total']}",True,C_GOOD),(w//2+80,y))
        grand_total+=item["total"]
        y+=18

    y+=10; pygame.draw.line(screen,C_PANEL_HI,(40,y),(w-60,y)); y+=10
    screen.blit(font.render(f"GRAND TOTAL: ${grand_total:,}",True,C_GOOD),(w//2-80,y))

    # Filter replacement schedule
    y+=35
    screen.blit(font.render("FILTER REPLACEMENT SCHEDULE:",True,C_ACCENT),(40,y)); y+=22
    for f in FILTER_SCHEDULE:
        txt=f"  {f['stage']}: every {f['interval_days']}d  ${f['cost_usd']}  {f['time_min']}min  ({f['tool']})"
        screen.blit(font_sm.render(txt,True,C_TEXT_DIM),(40,y)); y+=16

    draw_title_block(screen,w,h,font,font_sm,f"BOM-{mode_name}")


def draw_sensor_panel(screen,w,h,font,font_sm,sensors,csm):
    """Live sensor readings panel (overlaid on 3D views)."""
    px=10; py=50
    draw_panel(screen,px,py,260,260,"LIVE SENSORS",font); y=py+35
    sc=csm.state_color()
    pygame.draw.rect(screen,sc,(px+5,y,250,22))
    screen.blit(font_sm.render(f"State: {csm.state} ({csm.state_time:.1f}s)",True,(0,0,0) if csm.state=='RECIRC' else C_TEXT),(px+10,y+3))
    y+=30
    readings=[
        ("Temp",f"{sensors.temp_f:.1f} F",C_GOOD if HEATER["temp_range_min_f"]<=sensors.temp_f<=HEATER["temp_range_max_f"] else C_BAD),
        ("Flow",f"{sensors.flow_gpm:.2f} GPM",C_TEXT),
        ("Pressure",f"{sensors.pressure_psi:.1f} PSI",C_TEXT),
        ("Turbidity",f"{sensors.turbidity_ntu:.2f} NTU",C_GOOD if sensors.turbidity_ntu<SENSORS["turbidity"]["alert"] else C_BAD),
        ("Conductivity",f"{sensors.conductivity_us:.0f} uS/cm",C_GOOD if sensors.conductivity_us<SENSORS["conductivity"]["alert"] else C_BAD),
        ("Level",f"{sensors.level_mm:.0f} mm",C_TEXT),
        ("Soap",f"{sensors.soap_ppm:.1f} ppm",C_GOOD if sensors.soap_ppm<30 else C_WARN),
        ("Pump RPM",f"{sensors.pump_rpm:.0f}",C_TEXT),
        ("UV",f"{'ACTIVE' if sensors.uv_active else 'OFF'}",C_UV_GLOW if sensors.uv_active else C_TEXT_DIM),
    ]
    for label,val,col in readings:
        # Colored status dot
        pygame.draw.circle(screen,col,(px+12,y+6),3)
        screen.blit(font_sm.render(label,True,C_TEXT_DIM),(px+20,y))
        screen.blit(font_sm.render(val,True,col),(px+140,y)); y+=16
    # Alerts
    alerts=sensors.alerts()
    if alerts:
        y+=5
        for a in alerts:
            pygame.draw.circle(screen,C_BAD,(px+12,y+6),3)
            screen.blit(font_sm.render(f"!! {a}",True,C_BAD),(px+20,y)); y+=16
    # Isolation stats
    y+=5
    screen.blit(font_sm.render(f"Users: {csm.user_count}  Drained: {csm.water_drained_gal:.1f}gal",True,C_ACCENT),(px+10,y)); y+=16
    screen.blit(font_sm.render(f"Isolation: {'ON' if csm.isolation_mode else 'OFF'}",True,C_GOOD if csm.isolation_mode else C_WARN),(px+10,y))
    y+=16
    screen.blit(font_sm.render(f"Spray: {SPRAY_MODES[0]['name']}",True,C_ACCENT),(px+10,y))


def draw_cost_panel(screen,w,h,font,font_sm,model,csm,sensors):
    """Real-time cost-per-minute panel overlaid on 3D and SIM views."""
    px=10; py=320
    draw_panel(screen,px,py,260,175,"REAL-TIME COST",font); y=py+35
    # Compute per-minute costs
    # Recirc energy: heater + pump + UV per minute
    # Heater: maintains temp on recirculating water (heat loss only due to 85% recovery)
    flow=STALL["flow_gpm"] if model.mode!="house" else HOUSE["stall_flow_gpm"]
    if model.mode=="tub": flow=TUB["flow_gpm"]
    dt_pass=(HEATER["target_temp_f"]-HEATER["inlet_temp_f"])*(1.0-RECIRC["heat_recovery_frac"])
    kwh_heat_per_min=energy_to_heat_gal(flow,HEATER["target_temp_f"]-dt_pass,HEATER["target_temp_f"])/HEATER["efficiency"]/60.0
    kwh_pump_per_min=(PUMP["power_w"]/1000.0)/60.0
    kwh_uv_per_min=0.040/60.0
    kwh_total_per_min=kwh_heat_per_min+kwh_pump_per_min+kwh_uv_per_min
    # Water cost per minute (makeup only for recirc)
    makeup_per_min=RECIRC["makeup_per_hour_gal"]/60.0
    water_cost_per_min=makeup_per_min*(COST["water_per_gal"]+COST["sewer_per_gal"])
    # Grid energy cost
    grid_energy_cost_per_min=kwh_total_per_min*COST["electricity_per_kwh"]
    grid_total_per_min=grid_energy_cost_per_min+water_cost_per_min
    # Green energy cost (near-free: only water makeup)
    green_total_per_min=water_cost_per_min
    # Conventional cost per minute
    conv_gal_per_min=CONVENTIONAL["flow_gpm"]
    conv_kwh_per_min=energy_to_heat_gal(conv_gal_per_min,CONVENTIONAL["inlet_temp_f"],CONVENTIONAL["temp_f"])/60.0
    conv_water_per_min=conv_gal_per_min*(COST["water_per_gal"]+COST["sewer_per_gal"])
    conv_energy_per_min=conv_kwh_per_min*COST["electricity_per_kwh"]
    conv_total_per_min=conv_water_per_min+conv_energy_per_min
    # 5-hour projection
    five_hr_min=300
    grid_5hr=grid_total_per_min*five_hr_min
    green_5hr=green_total_per_min*five_hr_min
    conv_5hr=conv_total_per_min*five_hr_min
    # Display
    # Running state indicator
    is_running=csm.state in ("RECIRC","FRESH")
    if is_running:
        pulse=0.5+0.5*math.sin(pygame.time.get_ticks()*0.005)
        glow_col=tuple(int(c*pulse*0.4+20) for c in C_GOOD)
        pygame.draw.circle(screen,glow_col,(px+12,y+6),6)
        pygame.draw.circle(screen,C_GOOD,(px+12,y+6),4)
    else:
        pygame.draw.circle(screen,C_TEXT_DIM,(px+12,y+6),4)
    status_text="RUNNING" if is_running else "STANDBY"
    screen.blit(font_sm.render(f"Status: {status_text}",True,C_GOOD if is_running else C_TEXT_DIM),(px+22,y))
    y+=20
    # Cost per minute - grid
    screen.blit(font_sm.render("Grid power:",True,C_TEXT_DIM),(px+10,y))
    screen.blit(font_sm.render(f"${grid_total_per_min:.4f}/min",True,C_WARN),(px+130,y))
    y+=15
    # Cost per minute - green
    screen.blit(font_sm.render("Green energy:",True,C_TEXT_DIM),(px+10,y))
    screen.blit(font_sm.render(f"${green_total_per_min:.4f}/min",True,C_GOOD),(px+130,y))
    y+=15
    # Cost per minute - conventional
    screen.blit(font_sm.render("Conventional:",True,C_TEXT_DIM),(px+10,y))
    screen.blit(font_sm.render(f"${conv_total_per_min:.4f}/min",True,C_TEXT),(px+130,y))
    y+=18
    # Separator
    pygame.draw.line(screen,C_PANEL_HI,(px+10,y),(px+250,y),1); y+=5
    # 5-hour projection header
    screen.blit(font_sm.render("5-hr hot shower (300 min):",True,C_ACCENT),(px+10,y)); y+=16
    # Grid 5hr
    screen.blit(font_sm.render("  Grid:",True,C_TEXT_DIM),(px+10,y))
    screen.blit(font_sm.render(f"${grid_5hr:.2f}",True,C_WARN),(px+130,y)); y+=15
    # Green 5hr
    screen.blit(font_sm.render("  Green:",True,C_TEXT_DIM),(px+10,y))
    screen.blit(font_sm.render(f"${green_5hr:.2f}",True,C_GOOD),(px+130,y)); y+=15
    # Conventional 5hr
    screen.blit(font_sm.render("  Conv:",True,C_TEXT_DIM),(px+10,y))
    screen.blit(font_sm.render(f"${conv_5hr:.2f}",True,C_TEXT),(px+130,y)); y+=15
    # Savings note
    if conv_5hr>0:
        sav_pct=(1.0-grid_5hr/conv_5hr)*100
        screen.blit(font_sm.render(f"Grid saves {sav_pct:.0f}% vs conv",True,C_GOOD),(px+10,y))
        y+=14
    sav_pct_green=(1.0-green_5hr/conv_5hr)*100 if conv_5hr>0 else 0
    screen.blit(font_sm.render(f"Green saves {sav_pct_green:.1f}% vs conv",True,C_GOOD),(px+10,y))


def draw_title_block(screen,w,h,font,font_sm,plate_name):
    """Engineering title block in bottom-right corner."""
    tx=w-280; ty=h-130; tw=270; th=95
    draw_panel(screen,tx,ty,tw,th,font=font)
    y=ty+30
    screen.blit(font_sm.render(f"PLATE: {plate_name}",True,C_ACCENT),(tx+8,y)); y+=14
    screen.blit(font_sm.render(f"PROJECT: Endless Shower",True,C_TEXT),(tx+8,y)); y+=14
    screen.blit(font_sm.render(f"SCALE: 1:1 (to spec)  DATE: 2026-07",True,C_TEXT_DIM),(tx+8,y)); y+=14
    screen.blit(font_sm.render(f"REV: 2.0  SHEET: {plate_name}",True,C_TEXT_DIM),(tx+8,y)); y+=14
    screen.blit(font_sm.render(f"STD: NSF 350-equiv  CODE: UPC/IPC",True,C_TEXT_DIM),(tx+8,y))


def run_selftest():
    """Headless self-test: verify all calculations and geometry build without errors."""
    print("=== ENDLESS SHOWER SELF-TEST ===\n")
    ok=True
    # Test savings model
    m=SavingsModel()
    for mode in ["stall","tub","house"]:
        m.mode=mode
        s=m.savings(45,1)
        assert s["water_saved_gal"]>0, f"{mode}: water saved should be positive"
        assert s["water_saved_pct"]>80, f"{mode}: should be >80% water savings"
        assert s["energy_saved_kwh"]>0, f"{mode}: energy saved should be positive"
        print(f"  [{mode}] 45min: water={s['water_saved_gal']:.1f}gal ({s['water_saved_pct']:.0f}%) energy={s['energy_saved_kwh']:.2f}kWh money=${s['money_saved']:.2f}")
    # Test annual
    a=m.annual_savings(4,30)
    assert a["water_saved_gal_year"]>10000, "Annual water savings too low"
    assert a["money_saved_year"]>100, "Annual money savings too low"
    print(f"  Annual (4/day,30min): {a['water_saved_gal_year']:,.0f} gal ${a['money_saved_year']:,.0f}")
    # Test public house
    p=m.public_house_savings(200,15)
    assert p["water_saved_gal_year"]>100000, "Public house savings too low"
    print(f"  Public (200/day,15min): {p['water_saved_gal_year']:,.0f} gal ${p['money_saved_year']:,.0f}")
    # Test BOM totals
    stall_total=sum(i["total"] for i in BOM_STALL)
    house_total=sum(i["total"] for i in BOM_HOUSE)
    assert stall_total>500, "Stall BOM total too low"
    assert house_total>100000, "House BOM total too low"
    print(f"  BOM stall: ${stall_total:,}  house: ${house_total:,}")
    # Test control state machine
    csm=ControlStateMachine()
    csm.trigger_user_start()
    assert csm.state=="FRESH"
    csm.transition("RECIRC"); assert csm.state=="RECIRC"
    csm.transition("BACKFLUSH"); assert csm.state=="BACKFLUSH"
    csm.transition("RECIRC"); csm.trigger_user_end()
    assert csm.state in ("DISINFECT","STANDBY")
    assert csm.isolation_mode==True, "Isolation mode should be enabled"
    assert csm.water_drained_gal>=0, "Water drained should be tracked"
    print(f"  CSM: cycles={csm.cycle_count} users={csm.user_count} backflushes={csm.backflush_count} drained={csm.water_drained_gal:.1f}gal")
    # Test backwash reverse-flow cycle
    csm2=ControlStateMachine()
    csm2.trigger_user_start(); csm2.transition("RECIRC")
    csm2.trigger_backwash()
    assert csm2.state=="BACKFLUSH", "Manual backwash should enter BACKFLUSH state"
    assert csm2.backwash_active==True, "Backwash flag should be set"
    # Simulate backwash duration
    bw_dur=FILTRATION["backwash_duration_s"]
    csm2.update(bw_dur*0.5,0.0,m)
    assert csm2.state=="BACKFLUSH", "Backwash should still be active at 50%"
    assert csm2.backwash_gal_drained>0, "Backwash water drained should be tracked"
    csm2.update(bw_dur*0.6,0.0,m)  # complete the cycle
    assert csm2.state=="RECIRC", "Backwash should auto-reset to RECIRC"
    assert csm2.backwash_active==False, "Backwash flag should clear after reset"
    assert csm2.backflush_count>=1, "Backflush count should increment"
    bw_gal=FILTRATION["backwash_flow_gpm"]*(FILTRATION["backwash_duration_s"]/60.0)
    print(f"  Backwash: {FILTRATION['backwash_duration_s']}s @ {FILTRATION['backwash_flow_gpm']}GPM = {bw_gal:.2f}gal/cycle  recovery={FILTRATION['backwash_recovery_pct']}%")
    # Test public house per-user isolation
    p2=m.public_house_savings(200,15)
    assert p2["per_user_fill_gal"]==ISOLATION["per_user_fill_gal"], "Per-user fill should match isolation spec"
    assert p2["per_user_drain_gal"]==ISOLATION["per_user_drain_gal"], "Per-user drain should match isolation spec"
    assert p2["per_user_water_saved"]>0, "Per-user water saved should be positive"
    print(f"  Isolation: fill={p2['per_user_fill_gal']}gal drain={p2['per_user_drain_gal']}gal saved/user={p2['per_user_water_saved']:.1f}gal")
    # Test sensors
    ls=LiveSensors()
    ls.update(0.016,0.0,csm)
    assert 50<sensors_safe(ls.temp_f,150), "Temp out of range"
    print(f"  Sensors: temp={ls.temp_f:.1f}F turb={ls.turbidity_ntu:.2f}NTU soap={ls.soap_ppm:.1f}ppm")
    # Test geometry builders (just build, don't render)
    for builder,name in [(build_stall,"stall"),(build_tub,"tub"),(build_house,"house")]:
        meshes=builder(0.0)
        assert len(meshes)>5, f"{name}: too few meshes"
        print(f"  Geometry [{name}]: {len(meshes)} meshes")
    # Test environmental impact
    m.mode="stall"
    env=m.environmental_impact(4,30)
    assert env["co2_saved_kg_year"]>0, "CO2 savings should be positive"
    assert env["trees_equiv"]>0, "Tree equivalent should be positive"
    print(f"  Env: CO2={env['co2_saved_kg_year']:.0f}kg/yr trees={env['trees_equiv']:.0f} miles={env['miles_equiv']:.0f}")
    # Test ROI
    roi=m.roi_analysis(4,30)
    assert roi["capex"]>0, "CAPEX should be positive"
    assert roi["payback_years"]>0, "Payback should be positive"
    print(f"  ROI: capex=${roi['capex']:,} payback={roi['payback_years']:.1f}yr net10yr=${roi['net_10yr']:,.0f}")
    # Test pump curve
    pc=m.pump_curve(); shc=m.system_head_curve()
    assert len(pc)==20 and len(shc)==20, "Pump/system curves should have 20 points"
    print(f"  Pump curve: {len(pc)} pts  System head: {len(shc)} pts")
    # Test house ROI
    m.mode="house"
    roi_h=m.roi_analysis(200,15)
    assert roi_h["capex"]>100000, "House CAPEX should be >100k"
    print(f"  House ROI: capex=${roi_h['capex']:,} payback={roi_h['payback_years']:.1f}yr")
    # Test real-time cost calculations
    m.mode="stall"
    flow=STALL["flow_gpm"]
    dt_pass=(HEATER["target_temp_f"]-HEATER["inlet_temp_f"])*(1.0-RECIRC["heat_recovery_frac"])
    kwh_heat_per_min=energy_to_heat_gal(flow,HEATER["target_temp_f"]-dt_pass,HEATER["target_temp_f"])/HEATER["efficiency"]/60.0
    kwh_pump_per_min=(PUMP["power_w"]/1000.0)/60.0
    kwh_uv_per_min=0.040/60.0
    kwh_total_per_min=kwh_heat_per_min+kwh_pump_per_min+kwh_uv_per_min
    makeup_per_min=RECIRC["makeup_per_hour_gal"]/60.0
    water_cost_per_min=makeup_per_min*(COST["water_per_gal"]+COST["sewer_per_gal"])
    grid_cost_per_min=kwh_total_per_min*COST["electricity_per_kwh"]+water_cost_per_min
    green_cost_per_min=water_cost_per_min
    conv_gal_per_min=CONVENTIONAL["flow_gpm"]
    conv_kwh_per_min=energy_to_heat_gal(conv_gal_per_min,CONVENTIONAL["inlet_temp_f"],CONVENTIONAL["temp_f"])/60.0
    conv_cost_per_min=conv_gal_per_min*(COST["water_per_gal"]+COST["sewer_per_gal"])+conv_kwh_per_min*COST["electricity_per_kwh"]
    assert grid_cost_per_min>0, "Grid cost per min should be positive"
    assert green_cost_per_min<grid_cost_per_min, "Green cost should be less than grid"
    assert grid_cost_per_min<conv_cost_per_min, "Recirc grid cost should be less than conventional"
    grid_5hr=grid_cost_per_min*300; green_5hr=green_cost_per_min*300; conv_5hr=conv_cost_per_min*300
    assert conv_5hr>grid_5hr, "5hr conventional should cost more than recirc grid"
    print(f"  Cost/min: grid=${grid_cost_per_min:.4f} green=${green_cost_per_min:.4f} conv=${conv_cost_per_min:.4f}")
    print(f"  5-hr: grid=${grid_5hr:.2f} green=${green_5hr:.2f} conv=${conv_5hr:.2f}")
    print(f"\n  ALL TESTS PASSED. OK={ok}")
    return ok

def sensors_safe(val,limit):
    return val if val<limit else limit

def run_report():
    """Print full text report of all specs and savings."""
    print("="*70)
    print("ENDLESS SHOWER -- FULL ENGINEERING REPORT")
    print("="*70)
    print(f"\nSYSTEM: Recirculating Greywater Shower System")
    print(f"STANDARD: NSF 350-equivalent")
    print(f"\n--- FLOW RATES ---")
    print(f"  Stall: {STALL['flow_gpm']} GPM  |  Tub: {TUB['flow_gpm']} GPM  |  House: {HOUSE['stall_flow_gpm']} GPM/stall")
    print(f"\n--- FILTRATION ({FILTRATION['stages']} stages) ---")
    print(f"  1. Pre-filter: {FILTRATION['pre_filter_micron']}um (hair/debris) -- {FILTRATION['pre_filter_life_days']}d")
    print(f"  2. Activated carbon -- {FILTRATION['carbon_life_days']}d")
    print(f"  3. Microfilter: {FILTRATION['micro_micron']}um -- {FILTRATION['micro_life_days']}d")
    print(f"  4. Ultrafilter: {FILTRATION['ultra_micron']}um -- {FILTRATION['ultra_life_days']}d")
    print(f"  5. UV: {FILTRATION['uv_wavelength_nm']}nm {FILTRATION['uv_dose_mj_cm2']} mJ/cm2 -- {FILTRATION['uv_life_hours']}h")
    print(f"\n--- HEATING ---")
    print(f"  {HEATER['type']} {HEATER['power_kw']}kW {HEATER['efficiency']*100:.0f}% eff")
    print(f"  Target: {HEATER['target_temp_f']:.0f}F  Range: {HEATER['temp_range_min_f']}-{HEATER['temp_range_max_f']}F")
    print(f"  Coil: {HEATER['coil_turns']} turns {HEATER['voltage']}V")
    print(f"\n--- HEAT RECOVERY ---")
    print(f"  {HEAT_RECOVERY['type']}")
    print(f"  Effectiveness: {HEAT_RECOVERY['effectiveness']*100:.0f}%")
    print(f"  Drain: {HEAT_RECOVERY['drain_temp_in_f']}F -> {HEAT_RECOVERY['drain_temp_out_f']}F")
    print(f"  Inlet: {HEAT_RECOVERY['inlet_temp_in_f']}F -> {HEAT_RECOVERY['inlet_temp_out_f']}F")
    print(f"\n--- SOAP/ESSENCE FILTRATION ---")
    print(f"  Target residual: {SOAP_FILTRATION['soap_essence_target_ppm']} ppm")
    print(f"  Overall removal: {SOAP_FILTRATION['overall_soap_removal']*100:.0f}%")
    print(f"  Biofilm: {SOAP_FILTRATION['biofilm_control']}")
    print(f"  Self-cleaning: {SOAP_FILTRATION['self_cleaning']}")
    print(f"\n--- PUMP ---")
    print(f"  {PUMP['type']} {PUMP['power_w']}W {PUMP['rated_gpm']}GPM @ {PUMP['rated_psi']}PSI")
    print(f"\n--- SENSORS ---")
    for k,v in SENSORS.items():
        print(f"  {k}: {v['type']} ({v['unit']})")
    print(f"\n--- CONTROL STATES ---")
    for s in CONTROL_STATES: print(f"  {s}")
    print(f"\n--- SPRAY MODES ---")
    for s in SPRAY_MODES: print(f"  {s['name']}: {s['desc']}")
    print(f"\n--- VANDAL RESISTANCE (Public) ---")
    for k,v in VANDAL.items(): print(f"  {k}: {v}")
    print(f"\n--- PER-USER WATER ISOLATION (Public Facilities) ---")
    print(f"  Protocol: {ISOLATION['protocol']}")
    print(f"  Cross-sharing: {'PROHIBITED' if ISOLATION['no_cross_sharing'] else 'allowed'}")
    print(f"  Per-user fill: {ISOLATION['per_user_fill_gal']} gal (fresh water)")
    print(f"  Per-user drain: {ISOLATION['per_user_drain_gal']} gal (to sewer after use)")
    print(f"  Disinfect between users: {ISOLATION['disinfect_between_users']} ({ISOLATION['disinfect_duration_s']}s UV+heat)")
    print(f"  Stall independent loop: {ISOLATION['stall_independent_loop']}")
    print(f"  Central eq tank: {ISOLATION['central_eq_tank_purpose']}")
    print(f"  Manifold: {ISOLATION['manifold_purpose']}")
    print(f"  Water disposal: {ISOLATION['water_disposal']}")
    print(f"  Residential: {ISOLATION['residential_mode']}")
    print(f"  Benefit: {ISOLATION['prolonged_shower_benefit']}")
    print(f"\n--- SAVINGS ---")
    m=SavingsModel()
    for dur in [8,30,45,120]:
        s=m.savings(dur,1)
        print(f"  {dur}min: water={s['water_saved_gal']:.1f}gal({s['water_saved_pct']:.0f}%) energy={s['energy_saved_kwh']:.2f}kWh(${s['money_saved']:.2f})")
    a=m.annual_savings(4,30)
    print(f"\n  Annual household: {a['water_saved_gal_year']:,.0f} gal ${a['money_saved_year']:,.0f}")
    p=m.public_house_savings(200,15)
    print(f"  Annual public: {p['water_saved_gal_year']:,.0f} gal ${p['money_saved_year']:,.0f}")
    # Environmental
    env=m.environmental_impact(4,30)
    env_p=m.environmental_impact(200,15)
    print(f"\n--- ENVIRONMENTAL IMPACT ---")
    print(f"  Household: {env['co2_saved_kg_year']:.0f} kg CO2/yr  ({env['trees_equiv']:.0f} trees  {env['miles_equiv']:.0f} miles)")
    print(f"  Public:    {env_p['co2_saved_kg_year']:.0f} kg CO2/yr  ({env_p['trees_equiv']:.0f} trees  {env_p['miles_equiv']:.0f} miles)")
    # ROI
    m.mode="stall"; roi=m.roi_analysis(4,30)
    m.mode="house"; roi_h=m.roi_analysis(200,15)
    print(f"\n--- ROI / PAYBACK ---")
    print(f"  Stall: capex=${roi['capex']:,} opex=${roi['opex']:,}/yr payback={roi['payback_years']:.1f}yr net10yr=${roi['net_10yr']:,.0f}")
    print(f"  House: capex=${roi_h['capex']:,} opex=${roi_h['opex']:,}/yr payback={roi_h['payback_years']:.1f}yr net10yr=${roi_h['net_10yr']:,.0f}")
    print(f"\n--- BOM ---")
    print(f"  Stall unit: ${sum(i['total'] for i in BOM_STALL):,}")
    print(f"  House (12-stall): ${sum(i['total'] for i in BOM_HOUSE):,}")
    print(f"\n--- FILTER SCHEDULE ---")
    for f in FILTER_SCHEDULE:
        print(f"  {f['stage']}: {f['interval_days']}d ${f['cost_usd']} {f['time_min']}min")
    print(f"\n--- ELECTRICAL ---")
    for c in ELECTRICAL['circuits']:
        print(f"  {c['name']}: {c['voltage']}V {c['breaker_a']}A {c['load_w']}W AWG{c['wire_awg']}")
    print(f"\n" + "="*70)


# === SECTION 5c: OPTIMIZATION, INSTALLATION, WATER QUALITY VIEWS ===

def draw_opt_view(screen,w,h,model,font,font_sm,angle):
    """Optimization view: ROI, payback, CO2, pump curve, system head."""
    draw_gradient_bg(screen,w,h)
    draw_panel(screen,0,0,w,40,font=font)
    screen.blit(font.render("ENDLESS SHOWER -- Optimization & ROI Analysis",True,C_ACCENT),(10,10))

    # ROI panel
    roi=model.roi_analysis(4,30)
    draw_panel(screen,10,50,380,220,"ROI & PAYBACK",font); y=85
    rows=[
        ("Capital Cost (CAPEX)",f"${roi['capex']:,}",C_WARN),
        ("Annual Operating Cost",f"${roi['opex']:,}",C_BAD),
        ("Annual Money Saved",f"${roi['annual_money_saved']:,.0f}",C_GOOD),
        ("Net Annual Savings",f"${roi['net_annual']:,.0f}",C_GOOD if roi['net_annual']>0 else C_BAD),
        ("","",C_TEXT),
        ("Payback Period",f"{roi['payback_years']:.1f} years",C_GOOD if roi['payback_years']<5 else C_WARN),
        ("10-Year Net Savings",f"${roi['net_10yr']:,.0f}",C_GOOD if roi['net_10yr']>0 else C_BAD),
    ]
    for label,val,col in rows:
        if label:
            screen.blit(font_sm.render(label,True,C_TEXT_DIM),(20,y))
        if val:
            screen.blit(font_sm.render(val,True,col),(230,y))
        y+=18

    # Operating cost breakdown
    draw_panel(screen,10,280,380,120,"ANNUAL OPERATING COSTS",font); y=315
    if model.mode=="house":
        costs=[("Filter Replacements",ROI["house_filter_annual"],C_FILTER),
               ("Electricity",ROI["house_elec_annual"],C_HEATER),
               ("Maintenance",ROI["maintenance_annual_house"],C_PUMP)]
    else:
        costs=[("Filter Replacements",ROI["stall_filter_annual"],C_FILTER),
               ("Electricity",ROI["stall_elec_annual"],C_HEATER),
               ("Maintenance",ROI["maintenance_annual_stall"],C_PUMP)]
    for label,val,col in costs:
        screen.blit(font_sm.render(label,True,C_TEXT_DIM),(20,y))
        screen.blit(font_sm.render(f"${val:,}",True,col),(230,y)); y+=18
    total_opex=sum(c[1] for c in costs)
    screen.blit(font_sm.render(f"Total: ${total_opex:,}/yr",True,C_TEXT),(20,y))

    # Environmental impact
    env=model.environmental_impact(4,30)
    draw_panel(screen,400,50,380,200,"ENVIRONMENTAL IMPACT (Annual)",font); y=85
    rows=[
        ("CO2 from energy saved",f"{env['co2_energy']:.0f} kg",C_GOOD),
        ("CO2 from water saved",f"{env['co2_water']:.0f} kg",C_GOOD),
        ("CO2 from gas heating avoided",f"{env['co2_gas']:.0f} kg",C_GOOD),
        ("Total CO2 Saved",f"{env['co2_saved_kg_year']:.0f} kg/yr",C_ACCENT),
        ("","",C_TEXT),
        ("Equivalent trees planted",f"{env['trees_equiv']:.0f} trees/yr",C_GOOD),
        ("Equivalent miles not driven",f"{env['miles_equiv']:.0f} mi/yr",C_GOOD),
        ("Water saved",f"{env['water_saved_gal_year']:,.0f} gal/yr",C_FRESH),
    ]
    for label,val,col in rows:
        if label: screen.blit(font_sm.render(label,True,C_TEXT_DIM),(410,y))
        if val: screen.blit(font_sm.render(val,True,col),(620,y))
        y+=18

    # Public house environmental
    env_p=model.environmental_impact(200,15)
    draw_panel(screen,400,260,380,140,"PUBLIC HOUSE ENVIRONMENTAL",font); y=295
    rows=[
        ("CO2 Saved",f"{env_p['co2_saved_kg_year']:.0f} kg/yr",C_ACCENT),
        ("Trees equivalent",f"{env_p['trees_equiv']:.0f} trees/yr",C_GOOD),
        ("Miles equivalent",f"{env_p['miles_equiv']:.0f} mi/yr",C_GOOD),
        ("Water saved",f"{env_p['water_saved_gal_year']:,.0f} gal/yr",C_FRESH),
    ]
    for label,val,col in rows:
        screen.blit(font_sm.render(label,True,C_TEXT_DIM),(410,y))
        screen.blit(font_sm.render(val,True,col),(620,y)); y+=18

    # Pump curve chart
    pc=model.pump_curve(); shc=model.system_head_curve()
    draw_panel(screen,790,50,380,220,"PUMP CURVE vs SYSTEM HEAD",font)
    chart_x=810; chart_y=90; chart_w=340; chart_h=140
    # Grid lines
    for gi in range(5):
        gx=chart_x+chart_w*gi//5
        pygame.draw.line(screen,C_PANEL_HI,(gx,chart_y),(gx,chart_y+chart_h),1)
        gy=chart_y+chart_h*gi//5
        pygame.draw.line(screen,C_PANEL_HI,(chart_x,gy),(chart_x+chart_w,gy),1)
    pygame.draw.line(screen,C_TEXT_DIM,(chart_x,chart_y+chart_h),(chart_x+chart_w,chart_y+chart_h),1)  # x-axis
    pygame.draw.line(screen,C_TEXT_DIM,(chart_x,chart_y),(chart_x,chart_y+chart_h),1)  # y-axis
    screen.blit(font_sm.render("GPM",True,C_TEXT_DIM),(chart_x+chart_w-30,chart_y+chart_h+5))
    screen.blit(font_sm.render("PSI",True,C_TEXT_DIM),(chart_x-25,chart_y-5))
    max_q=PUMP["max_gpm"]*1.2; max_p=PUMP["rated_psi"]*1.1
    # Pump curve (blue) with filled area
    pts_pump=[(chart_x+q/max_q*chart_w, chart_y+chart_h-p/max_p*chart_h) for q,p in pc]
    if len(pts_pump)>=2:
        fill_pts=pts_pump+[(chart_x+chart_w,chart_y+chart_h),(chart_x,chart_y+chart_h)]
        fill_surf=pygame.Surface((chart_w+2,chart_h+2),pygame.SRCALPHA)
        adj=[(p[0]-chart_x,p[1]-chart_y) for p in fill_pts]
        pygame.draw.polygon(fill_surf,(*C_ACCENT,30),adj)
        screen.blit(fill_surf,(chart_x,chart_y))
        pygame.draw.aalines(screen,C_ACCENT,False,pts_pump)
    # System head curve (orange)
    pts_sys=[(chart_x+q/max_q*chart_w, chart_y+chart_h-p/max_p*chart_h) for q,p in shc]
    if len(pts_sys)>=2: pygame.draw.aalines(screen,C_HEATER,False,pts_sys)
    # Operating point with pulsing glow
    op_x=chart_x+STALL["flow_gpm"]/max_q*chart_w
    op_y=chart_y+chart_h-PUMP["rated_psi"]*0.7/max_p*chart_h
    pulse=0.5+0.5*math.sin(angle*3)
    pygame.draw.circle(screen,tuple(int(c*0.3) for c in C_GOOD),(int(op_x),int(op_y)),int(7+pulse*3))
    pygame.draw.circle(screen,C_GOOD,(int(op_x),int(op_y)),5)
    screen.blit(font_sm.render("OP",True,C_GOOD),(op_x+8,op_y-8))
    # Legend
    pygame.draw.line(screen,C_ACCENT,(chart_x+10,chart_y+chart_h+20),(chart_x+30,chart_y+chart_h+20),2)
    screen.blit(font_sm.render("Pump Curve",True,C_TEXT),(chart_x+35,chart_y+chart_h+14))
    pygame.draw.line(screen,C_HEATER,(chart_x+130,chart_y+chart_h+20),(chart_x+150,chart_y+chart_h+20),2)
    screen.blit(font_sm.render("System Head",True,C_TEXT),(chart_x+155,chart_y+chart_h+14))

    # Savings vs shower duration chart
    draw_panel(screen,790,280,380,200,"SAVINGS vs DURATION",font)
    chart_x2=810; chart_y2=320; chart_w2=340; chart_h2=130
    # Grid lines
    for gi in range(5):
        gx=chart_x2+chart_w2*gi//5
        pygame.draw.line(screen,C_PANEL_HI,(gx,chart_y2),(gx,chart_y2+chart_h2),1)
        gy=chart_y2+chart_h2*gi//5
        pygame.draw.line(screen,C_PANEL_HI,(chart_x2,gy),(chart_x2+chart_w2,gy),1)
    pygame.draw.line(screen,C_TEXT_DIM,(chart_x2,chart_y2+chart_h2),(chart_x2+chart_w2,chart_y2+chart_h2),1)
    pygame.draw.line(screen,C_TEXT_DIM,(chart_x2,chart_y2),(chart_x2,chart_y2+chart_h2),1)
    screen.blit(font_sm.render("min",True,C_TEXT_DIM),(chart_x2+chart_w2-15,chart_y2+chart_h2+5))
    screen.blit(font_sm.render("gal",True,C_TEXT_DIM),(chart_x2-20,chart_y2-5))
    durations=list(range(5,125,5))
    max_gal=max(model.savings(d,1)["water_saved_gal"] for d in durations)
    pts_water=[(chart_x2+d/120*chart_w2, chart_y2+chart_h2-model.savings(d,1)["water_saved_gal"]/max_gal*chart_h2) for d in durations]
    # Filled area under water curve
    if len(pts_water)>=2:
        fill_pts=pts_water+[(chart_x2+chart_w2,chart_y2+chart_h2),(chart_x2,chart_y2+chart_h2)]
        fill_surf=pygame.Surface((chart_w2+2,chart_h2+2),pygame.SRCALPHA)
        adj=[(p[0]-chart_x2,p[1]-chart_y2) for p in fill_pts]
        pygame.draw.polygon(fill_surf,(*C_FRESH,30),adj)
        screen.blit(fill_surf,(chart_x2,chart_y2))
        pygame.draw.aalines(screen,C_FRESH,False,pts_water)
    pts_money=[(chart_x2+d/120*chart_w2, chart_y2+chart_h2-model.savings(d,1)["money_saved"]/model.savings(120,1)["money_saved"]*chart_h2) for d in durations]
    if len(pts_money)>=2: pygame.draw.aalines(screen,C_GOOD,False,pts_money)
    pygame.draw.line(screen,C_FRESH,(chart_x2+10,chart_y2+chart_h2+20),(chart_x2+30,chart_y2+chart_h2+20),2)
    screen.blit(font_sm.render("Water Saved",True,C_TEXT),(chart_x2+35,chart_y2+chart_h2+14))
    pygame.draw.line(screen,C_GOOD,(chart_x2+150,chart_y2+chart_h2+20),(chart_x2+170,chart_y2+chart_h2+20),2)
    screen.blit(font_sm.render("Money Saved",True,C_TEXT),(chart_x2+175,chart_y2+chart_h2+14))

    draw_title_block(screen,w,h,font,font_sm,"OPT")


def draw_install_view(screen,w,h,font,font_sm,angle):
    """Installation layout for residential vs public facility."""
    draw_gradient_bg(screen,w,h)
    draw_panel(screen,0,0,w,40,font=font)
    screen.blit(font.render("ENDLESS SHOWER -- Installation Layout",True,C_ACCENT),(10,10))

    # Left: residential installation
    draw_panel(screen,10,50,(w//2)-20,h-200,"RESIDENTIAL INSTALLATION",font)
    bx=30; by=90; bw=(w//2)-60; bh=h-260
    pygame.draw.rect(screen,(10,30,60),(bx,by,bw,bh))
    for gx in range(bx,bx+bw,40):
        pygame.draw.line(screen,(20,50,80),(gx,by),(gx,by+bh),1)
    for gy in range(by,by+bh,40):
        pygame.draw.line(screen,(20,50,80),(bx,gy),(bx+bw,gy),1)

    # Bathroom outline
    cx=bx+bw//2; cy=by+bh//2
    pygame.draw.rect(screen,C_BUILDING,(bx+30,by+30,bw-60,bh-60),2)
    screen.blit(font_sm.render("Bathroom (typical 5x8 ft)",True,C_ACCENT),(bx+40,by+40))
    # Shower stall
    pygame.draw.rect(screen,C_GLASS,(cx-80,by+60,160,200),2)
    screen.blit(font_sm.render("Shower Stall\n900x900mm",True,C_TEXT),(cx-50,by+70))
    # Buffer tank under
    pygame.draw.rect(screen,C_TANK,(cx-40,by+260,80,40),2)
    screen.blit(font_sm.render("Buffer Tank",True,C_TEXT_DIM),(cx-35,by+265))
    # Filter tube
    pygame.draw.rect(screen,C_FILTER,(cx+90,by+100,25,160),2)
    screen.blit(font_sm.render("Filter\nTube",True,C_TEXT),(cx+120,by+120))
    # Pump
    pygame.draw.rect(screen,C_PUMP,(cx-120,by+200,30,30),2)
    screen.blit(font_sm.render("Pump",True,C_TEXT_DIM),(cx-120,by+232))
    # Heater
    pygame.draw.rect(screen,C_HEATER,(cx-120,by+150,30,40),2)
    screen.blit(font_sm.render("Heater",True,C_TEXT_DIM),(cx-155,by+160))
    # Control panel on wall
    pygame.draw.rect(screen,C_ACCENT,(bx+50,by+80,40,30),2)
    screen.blit(font_sm.render("Panel",True,C_ACCENT),(bx+55,by+85))
    # Fresh water inlet
    pygame.draw.line(screen,C_FRESH,(bx+30,by+150),(bx+50,by+150),3)
    screen.blit(font_sm.render("Fresh\nInlet",True,C_FRESH),(bx+30,by+130))
    # Overflow to sewer
    pygame.draw.line(screen,C_DRAIN,(bx+bw-50,by+200),(bx+bw-30,by+200),3)
    screen.blit(font_sm.render("Sewer",True,C_DRAIN),(bx+bw-60,by+185))
    # Pipes with animated flow
    for p1,p2,col in [
        ((cx,by+260),(cx,by+280),C_DRAIN),((cx+40,by+280),(cx+90,by+180),C_RECYCLED),
        ((cx+115,by+180),(cx-90,by+215),C_RECYCLED),((cx-120,by+190),(cx-120,by+170),C_RECYCLED),
        ((cx-120,by+150),(cx-80,by+80),C_WATER_HOT),
    ]:
        pygame.draw.line(screen,col,p1,p2,2)
        # Animated flow dot
        ft=(angle*1.5)%1.0
        fdx=p1[0]+(p2[0]-p1[0])*ft; fdy=p1[1]+(p2[1]-p1[1])*ft
        pygame.draw.circle(screen,C_FLOW_ARROW,(int(fdx),int(fdy)),3)
    # Dimensions
    screen.blit(font_sm.render("900mm",True,C_WARN),(cx-40,by+55))
    screen.blit(font_sm.render("2200mm",True,C_WARN),(cx+85,by+120))
    # Notes
    y=by+bh-80
    notes=["RESIDENTIAL NOTES:","- Fits under standard shower pan","- 120V pump, 240V heater circuit",
           "- Backflow preventer on fresh inlet","- Air gap on overflow","- Purple pipe for recycled water"]
    for n in notes:
        screen.blit(font_sm.render(n,True,C_TEXT_DIM if n.startswith("-") else C_ACCENT),(bx+30,y)); y+=14

    # Right: public facility installation
    draw_panel(screen,w//2+10,50,(w//2)-20,h-200,"PUBLIC FACILITY INSTALLATION",font)
    bx2=w//2+30; by2=90; bw2=(w//2)-60; bh2=h-260
    pygame.draw.rect(screen,(10,30,60),(bx2,by2,bw2,bh2))
    for gx in range(bx2,bx2+bw2,40):
        pygame.draw.line(screen,(20,50,80),(gx,by2),(gx,by2+bh2),1)
    for gy in range(by2,by2+bh2,40):
        pygame.draw.line(screen,(20,50,80),(bx2,gy),(bx2+bw2,gy),1)

    # Building outline
    pygame.draw.rect(screen,C_BUILDING,(bx2+30,by2+30,bw2-60,bh2-60),2)
    screen.blit(font_sm.render("Shower House (18x12m)",True,C_ACCENT),(bx2+40,by2+40))
    # Stalls (two rows) with gradient fill
    for row in range(2):
        ry2=by2+70+row*120
        for i in range(5):
            sx2=bx2+50+i*70
            # Gradient stall fill
            for si in range(90):
                t=si/90
                r=int(C_STALL_WALL[0]*(0.3+0.2*(1-t))); g=int(C_STALL_WALL[1]*(0.3+0.2*(1-t))); b=int(C_STALL_WALL[2]*(0.3+0.2*(1-t)))
                r=max(0,min(255,r)); g=max(0,min(255,g)); b=max(0,min(255,b))
                pygame.draw.line(screen,(r,g,b),(sx2,ry2+si),(sx2+55,ry2+si))
            pygame.draw.rect(screen,C_STALL_WALL,(sx2,ry2,55,90),1)
    # Manifold with animated flow
    pygame.draw.line(screen,tuple(int(c*0.4) for c in C_RECYCLED),(bx2+40,by2+60),(bx2+bw2-40,by2+60),5)
    pygame.draw.line(screen,C_RECYCLED,(bx2+40,by2+60),(bx2+bw2-40,by2+60),3)
    # Animated flow dots on manifold
    for mi in range(4):
        mft=(angle*0.8+mi*0.25)%1.0
        mfx=bx2+40+(bw2-80)*mft
        pygame.draw.circle(screen,C_FLOW_ARROW,(int(mfx),by2+60),3)
    # Treatment room
    cx2=bx2+bw2//2
    pygame.draw.rect(screen,C_FILTER,(cx2-80,by2+bh2-120,160,70),2)
    screen.blit(font_sm.render("Treatment Room",True,C_TEXT),(cx2-50,by2+bh2-110))
    # Eq tank
    pygame.draw.circle(screen,C_TANK,(cx2,by2+bh2-70),20,2)
    screen.blit(font_sm.render("Eq Tank",True,C_TEXT_DIM),(cx2+25,by2+bh2-75))
    # Manifold
    pygame.draw.line(screen,C_RECYCLED,(bx2+40,by2+60),(bx2+bw2-40,by2+60),3)
    screen.blit(font_sm.render("3\" Manifold",True,C_RECYCLED),(bx2+50,by2+45))
    # Signage
    screen.blit(font_sm.render("[RECYCLED WATER - NON-POTABLE]",True,C_RECYCLED),(bx2+50,by2+bh2-20))
    # Entry
    pygame.draw.line(screen,C_FLOOR,(bx2+30,by2+bh2//2),(bx2+30,by2+bh2//2+40),5)
    screen.blit(font_sm.render("ENTRY",True,C_TEXT_DIM),(bx2+35,by2+bh2//2+10))
    # Dimensions
    screen.blit(font_sm.render("18,000mm",True,C_WARN),(cx2-30,by2+40))
    screen.blit(font_sm.render("12,000mm",True,C_WARN),(bx2+15,by2+bh2//2))
    # Notes
    y=by2+bh2-80
    notes=["PUBLIC FACILITY NOTES:","- Vandal-resistant SS 304 enclosures","- Tamper-proof Torx fasteners",
           "- Epoxy flooring with drains","- PLC + SCADA control system","- Modular treatment skid (expandable)",
           "- 24/7 operation capable","- Auto-disinfection between users"]
    for n in notes:
        screen.blit(font_sm.render(n,True,C_TEXT_DIM if n.startswith("-") else C_ACCENT),(bx2+30,y)); y+=14

    draw_title_block(screen,w,h,font,font_sm,"INSTALL")


def draw_water_quality_graph(screen,w,h,font,font_sm,angle,csm,sensors):
    """Mini live water quality graph overlay — turbidity & soap over time."""
    # Store history in a static dict
    if not hasattr(draw_water_quality_graph,'history'):
        draw_water_quality_graph.history={'turb':[],'soap':[],'time':[]}
    hist=draw_water_quality_graph.history
    hist['turb'].append(sensors.turbidity_ntu)
    hist['soap'].append(sensors.soap_ppm)
    hist['time'].append(angle)
    if len(hist['turb'])>100:
        hist['turb']=hist['turb'][-100:]; hist['soap']=hist['soap'][-100:]; hist['time']=hist['time'][-100:]

    px=w-280; py=290
    draw_panel(screen,px,py,270,130,"WATER QUALITY (live)",font)
    # Mini chart
    cx=px+10; cy=py+35; cw=250; ch=80
    # Grid lines
    for gi in range(4):
        gy=cy+ch*gi//4
        pygame.draw.line(screen,C_PANEL_HI,(cx,gy),(cx+cw,gy),1)
    # Axis labels
    screen.blit(font_sm.render("100",True,C_TEXT_DIM),(cx-22,cy-2))
    screen.blit(font_sm.render("0",True,C_TEXT_DIM),(cx-12,cy+ch-8))
    if len(hist['turb'])>2:
        max_t=max(max(hist['turb']),1); max_s=max(max(hist['soap']),1)
        pts_t=[(cx+i/100*cw, cy+ch-v/max_t*ch*0.8) for i,v in enumerate(hist['turb'])]
        pts_s=[(cx+i/100*cw, cy+ch-v/max_s*ch*0.8) for i,v in enumerate(hist['soap'])]
        # Filled area under turbidity curve
        if len(pts_t)>=2:
            fill_pts=pts_t+[(cx+cw,cy+ch),(cx,cy+ch)]
            fill_surf=pygame.Surface((cw,ch+2),pygame.SRCALPHA)
            adj_pts=[(p[0]-cx,p[1]-cy) for p in fill_pts]
            pygame.draw.polygon(fill_surf,(*C_ACCENT,40),adj_pts)
            screen.blit(fill_surf,(cx,cy))
            pygame.draw.aalines(screen,C_ACCENT,False,pts_t)
        if len(pts_s)>=2:
            fill_pts2=pts_s+[(cx+cw,cy+ch),(cx,cy+ch)]
            fill_surf2=pygame.Surface((cw,ch+2),pygame.SRCALPHA)
            adj_pts2=[(p[0]-cx,p[1]-cy) for p in fill_pts2]
            pygame.draw.polygon(fill_surf2,(*C_RECYCLED,40),adj_pts2)
            screen.blit(fill_surf2,(cx,cy))
            pygame.draw.aalines(screen,C_RECYCLED,False,pts_s)
    # Current values with colored dot indicators
    pygame.draw.circle(screen,C_ACCENT,(px+8,py+123),3)
    screen.blit(font_sm.render(f"NTU: {sensors.turbidity_ntu:.2f}",True,C_ACCENT),(px+14,py+118))
    pygame.draw.circle(screen,C_RECYCLED,(px+128,py+123),3)
    screen.blit(font_sm.render(f"Soap: {sensors.soap_ppm:.1f}ppm",True,C_RECYCLED),(px+134,py+118))


# === SECTION 6: MAIN LOOP ===

def main():
    import sys
    # CLI modes
    args=sys.argv[1:]
    if "--selftest" in args:
        ok=run_selftest(); sys.exit(0 if ok else 1)
    if "--report" in args:
        run_report(); sys.exit(0)

    pygame.display.init()
    pygame.font.init()
    w,h=1280,800
    screen=pygame.display.set_mode((w,h),pygame.RESIZABLE)
    pygame.display.set_caption("Endless Shower -- Recirculating Greywater System v2.0")
    clock=pygame.time.Clock()
    _fp=pygame.font.match_font("consolas,couriernew,courier,monospace")
    font=pygame.font.Font(_fp,16)
    font_sm=pygame.font.Font(_fp,13)
    cam=Camera(); model=SavingsModel()
    csm=ControlStateMachine(); sensors=LiveSensors()
    modes=["STALL","TUB","HOUSE","SIM","PID","ELEC","BLUEPRINT","BOM","OPT","INSTALL"]; mode_idx=0
    angle=0.0; paused=False; show_labels=False; show_help=False; show_info=False
    show_sensors=True; exploded=False; spray_idx=0
    mouse_drag=False; mouse_pan=False; last_mouse=(0,0)
    running=True
    while running:
        dt=clock.tick(60)/1000.0
        for ev in pygame.event.get():
            if ev.type==pygame.QUIT: running=False
            elif ev.type==pygame.KEYDOWN:
                if ev.key==pygame.K_ESCAPE: running=False
                elif ev.key==pygame.K_TAB:
                    mode_idx=(mode_idx+1)%len(modes)
                    mn=modes[mode_idx]
                    if mn=="STALL": model.mode="stall"; cam.distance=3.5
                    elif mn=="TUB": model.mode="tub"; cam.distance=4.0
                    elif mn=="HOUSE": model.mode="house"; cam.distance=5.0
                    cam.pan_x=0; cam.pan_y=0
                elif ev.key==pygame.K_h: show_help=not show_help
                elif ev.key==pygame.K_i: show_info=not show_info
                elif ev.key==pygame.K_l: show_labels=not show_labels
                elif ev.key==pygame.K_p: paused=not paused
                elif ev.key==pygame.K_r: cam=Camera()
                elif ev.key in (pygame.K_PLUS,pygame.K_EQUALS):
                    model.shower_duration_min=min(120,model.shower_duration_min+5)
                elif ev.key==pygame.K_MINUS:
                    model.shower_duration_min=max(5,model.shower_duration_min-5)
                elif ev.key==pygame.K_LEFTBRACKET:
                    model.num_showers=max(1,model.num_showers-1)
                elif ev.key==pygame.K_RIGHTBRACKET:
                    model.num_showers=min(20,model.num_showers+1)
                elif ev.key==pygame.K_e: exploded=not exploded
                elif ev.key==pygame.K_s: show_sensors=not show_sensors
                elif ev.key==pygame.K_m:
                    spray_idx=(spray_idx+1)%len(SPRAY_MODES)
                elif ev.key==pygame.K_u: csm.trigger_user_start()
                elif ev.key==pygame.K_d: csm.trigger_user_end()
                elif ev.key==pygame.K_b: csm.trigger_backwash()
                elif ev.key==pygame.K_x: csm.emergency_purge()
            elif ev.type==pygame.MOUSEBUTTONDOWN:
                if ev.button==1: mouse_drag=True; last_mouse=ev.pos
                elif ev.button==3: mouse_pan=True; last_mouse=ev.pos
                elif ev.button==4: cam.zoom(-0.1)
                elif ev.button==5: cam.zoom(0.1)
            elif ev.type==pygame.MOUSEBUTTONUP:
                if ev.button==1: mouse_drag=False
                if ev.button==3: mouse_pan=False
            elif ev.type==pygame.MOUSEMOTION:
                if mouse_drag:
                    dx=ev.pos[0]-last_mouse[0]; dy=ev.pos[1]-last_mouse[1]
                    cam.orbit(dx,dy); last_mouse=ev.pos
                if mouse_pan:
                    dx=ev.pos[0]-last_mouse[0]; dy=ev.pos[1]-last_mouse[1]
                    cam.pan(dx,dy); last_mouse=ev.pos
            elif ev.type==pygame.VIDEORESIZE:
                w,h=ev.w,ev.h

        if not paused:
            angle+=dt*0.5
            csm.update(dt,angle,model)
            sensors.update(dt,angle,csm)

        mode_name=modes[mode_idx]

        if mode_name=="SIM":
            draw_sim_view(screen,w,h,model,font,font_sm,angle)
        elif mode_name=="PID":
            draw_pid(screen,w,h,font,font_sm,angle,csm,sensors)
        elif mode_name=="ELEC":
            draw_electrical(screen,w,h,font,font_sm,angle,csm)
        elif mode_name=="BLUEPRINT":
            draw_blueprint(screen,w,h,font,font_sm,angle, "HOUSE" if model.mode=="house" else ("TUB" if model.mode=="tub" else "STALL"))
        elif mode_name=="BOM":
            draw_bom_view(screen,w,h,font,font_sm,"HOUSE" if model.mode=="house" else "STALL")
        elif mode_name=="OPT":
            draw_opt_view(screen,w,h,model,font,font_sm,angle)
        elif mode_name=="INSTALL":
            draw_install_view(screen,w,h,font,font_sm,angle)
        else:
            draw_gradient_bg(screen,w,h)
            if mode_name=="STALL":
                meshes=build_stall(angle,csm)
            elif mode_name=="TUB":
                meshes=build_tub(angle,csm)
            else:
                meshes=build_house(angle,csm)
            if exploded:
                for m in meshes:
                    m.pivot=(m.pivot[0]*1.3,m.pivot[1]*1.3,m.pivot[2]*1.3)
            render_meshes(screen,meshes,angle,cam,w,h,show_labels,font_sm)
            draw_water_particles(screen,cam,w,h,angle,mode_name)
            draw_3d_dimensions(screen,cam,w,h,font_sm,mode_name)
            # Backflush state indicator
            if csm.state=="BACKFLUSH":
                bw_pct=csm.state_time/FILTRATION["backwash_duration_s"]
                draw_panel(screen,w//2-150,h//2-40,300,60,font=font_sm)
                screen.blit(font_sm.render("** REVERSE-FLOW BACKWASH CLEANING **",True,C_WARN),(w//2-145,h//2-32))
                # Progress bar
                bar_x=w//2-140; bar_y=h//2-12; bar_w=280; bar_h=8
                pygame.draw.rect(screen,C_PANEL_HI,(bar_x,bar_y,bar_w,bar_h))
                pygame.draw.rect(screen,C_WARN,(bar_x,bar_y,int(bar_w*bw_pct),bar_h))
                chem_txt=" + CHEMICAL WASH" if csm.chemical_wash_active else ""
                screen.blit(font_sm.render(f"Progress: {bw_pct*100:.0f}%{chem_txt}",True,C_TEXT),(w//2-140,h//2+2))
            elif csm.state=="PURGE":
                draw_panel(screen,w//2-100,h//2-20,200,30,font=font_sm)
                screen.blit(font_sm.render("!! EMERGENCY PURGE !!",True,C_BAD),(w//2-95,h//2-12))
            elif csm.state=="DISINFECT":
                draw_panel(screen,w//2-100,h//2-20,200,30,font=font_sm)
                screen.blit(font_sm.render("** DISINFECTION CYCLE **",True,C_UV_GLOW),(w//2-95,h//2-12))

        # HUD
        draw_hud(screen,w,h,mode_name,angle,cam,font,font_sm,model,show_help,show_info)

        # Sensor panel overlay on 3D and SIM modes
        if show_sensors and mode_name in ("STALL","TUB","HOUSE","SIM"):
            draw_sensor_panel(screen,w,h,font,font_sm,sensors,csm)
            draw_cost_panel(screen,w,h,font,font_sm,model,csm,sensors)
            draw_water_quality_graph(screen,w,h,font,font_sm,angle,csm,sensors)

        # Spray mode indicator (bottom-left)
        if mode_name in ("STALL","TUB","HOUSE"):
            sm=SPRAY_MODES[spray_idx]
            draw_panel(screen,10,h-60,200,30,font=font_sm)
            screen.blit(font_sm.render(f"Spray: {sm['name']} (M to cycle)",True,C_ACCENT),(15,h-52))

        pygame.display.flip()
    pygame.quit()

if __name__=="__main__":
    main()

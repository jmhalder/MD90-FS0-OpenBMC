#!/usr/bin/env python3
"""Generate the MD90-FS0 entity-manager board configuration from the vendor
SDR (004.sdr) and the ADC/tach assignments recovered from IS_fl.bin.

    gen-entity-manager.py 004.sdr > md90-fs0.json
"""
import json, subprocess, sys, os

here = os.path.dirname(os.path.abspath(__file__))
sdr = json.loads(subprocess.check_output(
    [sys.executable, os.path.join(here, 'sdr-thresholds.py'), sys.argv[1]]))

ADC_VREF = 2.5          # AST2400 ADC reference (V)

# ADC channel -> (vendor SDR name, friendly name, BridgeGpio)
ADC = [
    (0,  'P12V',            'P12V',            None),
    (1,  'P5V',             'P5V',             None),
    (2,  'P3V3',            'P3V3',            None),
    (3,  'P5V_STBY',        'P5V_STBY',        None),
    (4,  'P_1V05_PCH',      'P1V05_PCH',       None),
    (5,  'P_VBAT',          'P3V_BAT',         'VBAT_SENSE_EN'),
    (6,  'P_VCCIN_P0',      'PVCCIN_CPU0',     None),
    (7,  'P_VCCIN_P1',      'PVCCIN_CPU1',     None),
    (8,  'P_VDDQ_AB',       'PVDDQ_AB',        None),
    (9,  'P_VDDQ_CD',       'PVDDQ_CD',        None),
    (10, 'P_VDDQ_EF',       'PVDDQ_EF',        None),
    (11, 'P_VDDQ_GH',       'PVDDQ_GH',        None),
    (12, 'P_VCCIO_PCH',     'PVCCIO_PCH',      None),
    (13, 'P_1V5_PCH',       'P1V5_PCH',        None),
    (14, 'P_1V05_STBY_PCH', 'P1V05_STBY_PCH',  None),
    (15, 'P_1V0_AUX_LAN',   'P1V0_AUX_LAN',    None),
]
# Rails that are only powered while the host is on
HOST_RAILS = {'P12V', 'P5V', 'P3V3', 'P_VCCIN_P0', 'P_VCCIN_P1', 'P_VDDQ_AB',
              'P_VDDQ_CD', 'P_VDDQ_EF', 'P_VDDQ_GH', 'P_VCCIO_PCH', 'P_1V5_PCH',
              'P_1V05_PCH'}
FANS = ['CPU0_FAN', 'CPU1_FAN', 'SYS_FAN1', 'SYS_FAN2', 'SYS_FAN3', 'SYS_FAN4', 'SYS_FAN5']

def thresholds(th, prec=3):
    out = []
    names = {'UC': ('greater than', 'upper critical', 1),
             'UNC': ('greater than', 'upper non critical', 0),
             'LNC': ('less than', 'lower non critical', 0),
             'LC': ('less than', 'lower critical', 1)}
    for k in ('UC', 'UNC', 'LNC', 'LC'):
        if k in th:
            d, n, s = names[k]
            out.append({'Direction': d, 'Name': n, 'Severity': s, 'Value': round(th[k], prec)})
    return out

exposes = [{'Name': 'BMC', 'Type': 'BMC'}]

for ch, sname, name, bridge in ADC:
    s = sdr[sname][0]
    fs = s['full_scale']                      # rail voltage at ADC byte 0xff
    scale = round(ADC_VREF / fs, 4)         # dbus-sensors: rail = Vpin / ScaleFactor
    e = {'Index': ch, 'Name': name, 'ScaleFactor': scale,
         'Thresholds': thresholds(s['thresholds']), 'Type': 'ADC'}
    if sname in HOST_RAILS:
        e['PowerState'] = 'On'
    if bridge:
        e['BridgeGpio'] = [{'Name': bridge, 'Polarity': 'High'}]
        e['PollRate'] = 60
    exposes.append(e)

for i, f in enumerate(FANS):
    s = sdr[f][0]
    exposes.append({
        'Connector': {'Name': f + ' header', 'Pwm': i, 'Tachs': [i]},
        'Index': i, 'Name': f, 'PowerState': 'On',
        'Thresholds': [{'Direction': 'less than', 'Name': 'lower critical',
                        'Severity': 1, 'Value': s['thresholds']['LC']}],
        'Type': 'AspeedFan'})

for cpu in (1, 2):
    exposes.append({'Address': '0x%x' % (0x2f + cpu), 'Bus': 0, 'CpuID': cpu,
                    'Name': 'CPU %d' % cpu, 'Type': 'XeonCPU'})

pch = sdr['PCH_TEMP'][0]
exposes.append({'Address': '0x8', 'Class': 'METemp', 'Name': 'PCH Temp',
                'PowerState': 'On', 'Thresholds': thresholds(
                    {k: v for k, v in pch['thresholds'].items() if k in ('UC', 'UNC')}),
                'Type': 'IpmbSensor'})

# --- fan control: one zone, every PWM gets the same demand ----------------
zone = 'Zone 1'
exposes.append({'Name': zone, 'Type': 'Pid.Zone', 'FailSafePercent': 100,
                'MinThermalOutput': 30, 'CycleIntervalTimeMS': 1000,
                'UpdateThermalsTimeMS': 2000})
for i, f in enumerate(FANS):
    exposes.append({'Class': 'fan', 'FFGainCoefficient': 1.0, 'FFOffCoefficient': 0.0,
                    'ICoefficient': 0.0, 'ILimitMax': 0.0, 'ILimitMin': 0.0,
                    'Inputs': [f], 'Name': 'Fan PID %d' % (i + 1),
                    'NegativeHysteresis': 0.0, 'OutLimitMax': 100.0, 'OutLimitMin': 30.0,
                    'Outputs': ['Pwm %d' % (i + 1)], 'PCoefficient': 0.0,
                    'PositiveHysteresis': 0.0, 'SlewNeg': 0.0, 'SlewPos': 0.0,
                    'Type': 'Pid', 'Zones': [zone]})
# CPU die temperature -> fan duty floor (conservative; tune for your chassis)
exposes.append({'Class': 'temp', 'Inputs': ['Die CPU1', 'Die CPU2'],
                'MissingIsAcceptable': ['Die CPU2'],
                'Name': 'CPU Die Stepwise', 'NegativeHysteresis': 3.0,
                'PositiveHysteresis': 0.0,
                'Output': [30.0, 40.0, 55.0, 70.0, 85.0, 100.0],
                'Reading': [40.0, 55.0, 65.0, 72.0, 78.0, 85.0],
                'Type': 'Stepwise', 'Zones': [zone]})
exposes.append({'Class': 'temp', 'Inputs': ['PCH Temp'],
                'MissingIsAcceptable': ['PCH Temp'],
                'Name': 'PCH Stepwise', 'NegativeHysteresis': 3.0,
                'PositiveHysteresis': 0.0,
                'Output': [30.0, 50.0, 75.0, 100.0],
                'Reading': [60.0, 75.0, 85.0, 95.0],
                'Type': 'Stepwise', 'Zones': [zone]})

board = {
    'Exposes': exposes,
    'Name': 'MD90-FS0 Baseboard',
    'Probe': 'TRUE',
    'Type': 'Board',
    'xyz.openbmc_project.Inventory.Decorator.Asset': {
        'Manufacturer': 'GIGABYTE',
        'Model': 'MD90-FS0',
        'PartNumber': 'MD90-FS0',
        'SerialNumber': ''
    },
    'xyz.openbmc_project.Inventory.Item.System': {}
}
json.dump(board, sys.stdout, indent=4, sort_keys=False)
sys.stdout.write('\n')

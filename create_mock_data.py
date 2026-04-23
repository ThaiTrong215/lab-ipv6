import pandas as pd

data = [
    ["SRV-GW-01", "Gateway / Router", "192.168.1.1", "fd00::1", "255.255.255.0 / 64"],
    ["SRV-DC-01", "Domain Controller", "192.168.1.10", "fd00::10", "255.255.255.0 / 64"],
    ["SRV-APP-01", "Application Server", "192.168.1.20", "fd00::20", "255.255.255.0 / 64"],
    ["SRV-DB-01", "Database Server", "192.168.1.30", "fd00::30", "255.255.255.0 / 64"],
    ["SRV-WEB-01", "Web Server", "192.168.1.40", "fd00::40", "255.255.255.0 / 64"],
]

columns = ["Hostname", "Role", "IPv4 Address", "IPv6 Address (ULA)", "Subnet Mask / Prefix"]

df = pd.DataFrame(data, columns=columns)
df.to_excel("ipv6_data.xlsx", index=False)
print("Created ipv6_data.xlsx")

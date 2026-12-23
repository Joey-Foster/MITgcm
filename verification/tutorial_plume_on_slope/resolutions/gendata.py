"""
Generates input data files for MITgcm tutorial_plume_on_slope
Basic structure converted from MATLAB gendata.m
Changes added to support multiscale bathymetry testing
"""
import numpy as np
import matplotlib.pyplot as plt

# Precision and byte order settings - use proper NumPy dtype
prec = np.dtype('>f8')  # big-endian 64-bit float (equivalent to MATLAB 'real*8' with 'b')

def write_binary(path, array):
    if write_output:
        with open(path, 'wb') as fid:
            np.asarray(array, dtype=prec).ravel(order='F').tofile(fid)

#%% PARAMS TO CHANGE:
nx = 80 # default is 320
ny = 1
nz = 15 # default is 60

highres_sf = 15

delta = 50 # (meters)

#############################################
#      dimensionLESS parameterisation:      #
#             ε sin( 2pi x'/ε )             #
#    is equivalent to the dimensionFULL     #
#        δ/Δ sin[2pi (x/Δ) / (δ/Δ)]         #
#                                           #
#  therefore, in this file which constructs # 
#  the dimensionFULL bathymetry, the code   #
#  variable 'delta' plays the role of ε     #
#############################################

is_multiscale = False
is_coarse = True
is_stratified = False
is_windy = False
write_output = True

#%% PARAMS TO NOT CHANGE (unless you really want to)

H = 200.0 # nominal depth of model (meters)
Lx = 6.40e3 # size of domain

if not is_coarse: 
    nx *= highres_sf
    nz *= highres_sf

def construct_dx(nx):
    
    res1 = 2/3 * Lx / nx
    res2 = 2 * Lx / nx
    A = res2 - res1
    iswitch1 = 3/4 * nx
    width = 40
    if not is_coarse:
        width *= highres_sf
    
    dx = np.zeros(nx, dtype=np.float64)
    for i in range(nx):
        dx[i] = res1 + 0.5 * A * (np.tanh((i + 1 - iswitch1) / width) + 1)
        # dx[i] = Lx / nx  # uniform resolution alternative
    return dx

dx = construct_dx(nx)
dy = Lx / nx
dz = H / nz
print(f'delZ = {nz}*{dz:7.9g} <- Copy into input/data &PARM04\n')

# Calculate x coordinates
x = np.cumsum(dx, dtype=np.float64)

# visual check
plt.figure()
plt.plot(x/1000, dx)
plt.xlabel('X (km)')
plt.ylabel(r'$\Delta x$ (m)')
plt.title('x grid spacing')
plt.xlim([0, 6.5])
plt.grid(True)
plt.show()

write_binary('dx.bin', dx)

z = np.arange(-dz/2, -H-dz/2, -dz)

# Heat flux
Qo = 0 if is_stratified or is_windy else 200 # default is 200

xswitch = 2.50e3 + Lx / 2.0
qwidth = 0.1e3
Q = np.zeros((nx, ny), dtype=np.float64)
for i in range(nx):
    Q[i, :] = Q[i, :] + Qo * 0.5 * (np.tanh((Lx - x[i] - xswitch) / qwidth) + 1)
    # Q[i, :] = Q[i, :] + Qo * 0.5 * (np.tanh((x[i] - xswitch) / qwidth) + 1)  # alternative

# visual check
plt.figure()
plt.plot(x/1000, Q[:,0])
plt.xlabel('X (km)')
plt.ylabel(r'$Q$ (m)')
plt.title('Heat flux forcing')
plt.xlim([0, 6.5])
plt.grid(True)
plt.show()

write_binary('Qnet.forcing', Q)

# Initial Temperature profile
gravity = 9.81
talpha = 2.0e-4
N2 = 0.0
Tz =  N2 / (gravity * talpha)
Tref = Tz * z - np.mean(Tz * z)

np.random.seed(1729)
T = 0.01 * np.random.rand(nx, ny, nz)

if not is_stratified:
    # default 
    for k in range(nz):
        T[:, :, k] = T[:, :, k] + Tref[k]
else:
    # Hacky blob stratification
    Tstrat = np.zeros((nx, nz))
    
    blob = -0.1
    for i in range(nx):
        for k in range(nz):
            Tstrat[i,k] = blob if (x[i] < 500 and -150 < z[k] < -125 ) else 0
            
            T[i,:,k] = T[i,:,k] + Tstrat[i,k]

# visual check
plt.figure()
plt.pcolormesh(x/1000, z, T[:,0,:].T, shading='nearest', cmap='jet')
plt.colorbar(label=r'$\theta_0$ (degC)')
plt.xlabel('x (km)')
plt.ylabel('Depth (m)')
plt.title('Initial temperature')
plt.show()

write_binary('T.init', T)

# Slope control
slope = 0.15
offset = 1.5e3 + Lx / 2.0
dmax = -40.0
hdiff = dmax + H
xwidth = hdiff / (2.0 * slope)

def orig_bathy(i,j):
    return hdiff / 2 * (np.tanh((Lx - x[i] - offset) / xwidth) + 1) - H

def flat(i,j):
    return -H/2

def triangle(i,j):
    return (-H/3000 * x[i]) if x[i] <= 3000 else -H

def ramp(i,j):
    return (dmax/offset * x[i] - hdiff) if x[i] <= offset else -H

d = np.zeros((nx, ny), dtype=np.float64)
if is_multiscale:
    pert = np.zeros((nx, ny), dtype=np.float64)
    
for i in range(nx):
    for j in range(ny):
        # d[i, j] = hdiff/2 * (np.exp((x[i]-offset)/xwidth) - np.exp(-(x[i]-offset)/xwidth)) / (np.exp((x[i]-offset)/xwidth) + np.exp(-(x[i]-offset)/xwidth)) + hdiff/2 - H # alternative
        
        if not is_multiscale:
            d[i, j] = ramp(i, j)
        else:
            pert[i,j] = delta * np.sin(2*np.pi*x[i] / delta)
            d[i, j] = ramp(i, j) + pert[i,j]/50 #<- REMEMBER TO CHANGE THIS IN
                                                #   g0_functions.F AS WELL !!!

d[0, :] = 0.0

# visual check
plt.figure()
plt.plot(x/1000, d[:, 0])
plt.xlabel('x (km)')
plt.ylabel('Depth (m)')
plt.title('Bathymetry Profile')
plt.xlim([0, 6.5])
plt.grid(True)
plt.show()

write_binary('topog.slope', d)

# wind
if is_windy:
    tauMax = 1
    tau = tauMax*np.ones((nx,ny), dtype=np.float64)
    write_binary('windx_const.bin', tau)

if write_output:
    with open('setup.txt', 'w') as file:
        file.write('# Reminder file saved with input data generation script\n')
        file.write(f'{is_coarse = }\n')
        file.write(f'{is_stratified = }\n')
        file.write(f'{is_windy = }\n')
        file.write(f'{is_multiscale = }\n')
        if is_multiscale: 
            file.write(f'\t{delta = }m\n')
            file.write(f"\tepsilon range: {np.max(delta/dx):.6f} to {np.min(delta/dx):.6f}\n")
    
print(f"dx range: {np.min(dx):.6f} to {np.max(dx):.6f} m")
print(f"Temperature range: {np.min(T):.6f} to {np.max(T):.6f} degC")
print(f"Bathymetry range: {np.min(d):.6f} to {np.max(d):.6f} m")
print(f"Q forcing range: {np.min(Q):.6f} to {np.max(Q):.6f}\n")
if is_multiscale:
    print(f"epsilon range: {np.max(delta/dx):.6f} to {np.min(delta/dx):.6f}")

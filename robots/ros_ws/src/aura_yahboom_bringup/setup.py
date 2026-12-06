from glob import glob

from setuptools import find_packages, setup

package_name = 'aura_yahboom_bringup'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Lukasz Sawala',
    maintainer_email='149534912+LukaszSawala@users.noreply.github.com',
    description='The Yahboom car on the VM: robot model, odometry TF, command timeout',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'cmd_vel_timeout = aura_yahboom_bringup.cmd_vel_timeout:main',
        ],
    },
)

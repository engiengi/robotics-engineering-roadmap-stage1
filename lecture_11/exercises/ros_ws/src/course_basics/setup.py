from setuptools import setup
setup(name='course_basics',version='0.1.0',packages=['course_basics'],data_files=[('share/ament_index/resource_index/packages',['resource/course_basics']),('share/course_basics',['package.xml'])],entry_points={'console_scripts':['lab = course_basics.lab:main']})

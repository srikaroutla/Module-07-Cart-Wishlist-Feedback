import mysql.connector
con=mysql.connector.connect(
       host='localhost',
       user='root',
       password='srikar',
       database='product_recommendation'
)
cursor=con.cursor()
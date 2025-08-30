#!/usr/bin/env python
# coding: utf-8

# ### -----------------------------
# ### STEP 1: TRANSFORM
# ### -----------------------------

# In[8]:


import pandas as pd
from sqlalchemy import create_engine
import os
from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient
from io import BytesIO

load_dotenv()

user = os.getenv("POSTGRES_USER")
password = os.getenv("POSTGRES_PASSWORD")
db = os.getenv("POSTGRES_DB")
host = os.getenv("POSTGRES_HOST", "localhost")
port = os.getenv("POSTGRES_PORT", "5432")
engine = create_engine(f'postgresql://{user}:{password}@{host}:{port}/{db}')


# - 1. Load Excel

# In[9]:


load_dotenv()  # <- MUST come first

conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
container_name = os.getenv("AZURE_BLOB_CONTAINER", "datasets")
dataset_name = os.getenv("DATASET_BLOB_NAME")  # <-- this line is needed

# Connect to Blob Storage
blob_service_client = BlobServiceClient.from_connection_string(conn_str)
container_client = blob_service_client.get_container_client(container_name)

# Download the dataset as bytes
blob_client = container_client.get_blob_client(dataset_name)
stream = BytesIO()
blob_client.download_blob().readinto(stream)

# Read into pandas
stream.seek(0)
df = pd.read_excel(stream, sheet_name="Sheet1")
df.head()


# - Quick check

# In[10]:


df.info()
df.isnull().sum()


# - 2. Convert data types

# In[11]:


# Convert dates
df['Order Date'] = pd.to_datetime(df['Order Date'])
df['Ship Date'] = pd.to_datetime(df['Ship Date'])

# Convert numeric columns
df['Sales'] = pd.to_numeric(df['Sales'], errors='coerce')
df['Quantity'] = pd.to_numeric(df['Quantity'], errors='coerce')
df['Profit'] = pd.to_numeric(df['Profit'], errors='coerce')
df['Returns'] = pd.to_numeric(df['Returns'], errors='coerce')


# - 3. Remove empty values and

# In[12]:


df['Returns'] = df['Returns'].fillna(0)


# In[13]:


df = df[df['Returns'] == 0]


# In[14]:


cols_to_drop = ['Row ID+O6G3A1:R6', 'ind1', 'ind2']
df = df.drop(columns=[col for col in cols_to_drop if col in df.columns])


# ### Transform Results

# In[15]:


df.head()


# ### -----------------------------
# ### STEP 2: Star Model
# ### -----------------------------

# - Dimensions

# In[16]:


dim_customer = df[['Customer ID', 'Customer Name', 'City', 'Country', 'Region', 'Segment', 'State']].drop_duplicates().reset_index(drop=True)


# In[17]:


dim_product = df[['Product ID', 'Category', 'Sub-Category', 'Product Name']].drop_duplicates().reset_index(drop=True)


# In[18]:


dim_date_order = df[['Order Date']].drop_duplicates()
dim_date_order['Year'] = dim_date_order['Order Date'].dt.year
dim_date_order['Month'] = dim_date_order['Order Date'].dt.month
dim_date_order['Day'] = dim_date_order['Order Date'].dt.day


# In[19]:


dim_date_ship = df[['Ship Date']].drop_duplicates()
dim_date_ship['Year'] = dim_date_ship['Ship Date'].dt.year
dim_date_ship['Month'] = dim_date_ship['Ship Date'].dt.month
dim_date_ship['Day'] = dim_date_ship['Ship Date'].dt.day


# In[20]:


dim_shipMode = df[['Ship Mode']].drop_duplicates().reset_index(drop=True)


# In[21]:


dim_paymentMode = df[['Payment Mode']].drop_duplicates().reset_index(drop=True)


# - Fact

# In[22]:


fact_sales = df[['Order ID','Order Date','Ship Date','Ship Mode','Customer ID','Product ID','Sales','Quantity','Profit','Returns','Payment Mode','Segment','Region','State','Sub-Category']]


# - Profit Measure

# In[23]:


fact_sales = fact_sales.copy()
fact_sales['AvgDeliveryDays'] = (fact_sales['Ship Date'] - fact_sales['Order Date']).dt.days


# - Sales Forcast Table

# In[24]:


sales_forecast = fact_sales.groupby('Order Date', as_index=False).agg(
    Total_Sales=('Sales', 'sum')
)


# ### ---------------------------------
# ### STEP 4: Load Tables to PostgreSQL
# ### ---------------------------------

# In[25]:


from sqlalchemy.exc import SQLAlchemyError

try:
    dim_customer.to_sql('DIM: Customer', engine, if_exists='replace', index=False)
    dim_paymentMode.to_sql('DIM: Payment', engine, if_exists='replace', index=False)
    dim_product.to_sql('DIM: Product', engine, if_exists='replace', index=False)
    dim_shipMode.to_sql('DIM: Ship Mode', engine, if_exists='replace', index=False)
    dim_date_order.to_sql('DIM: Date Order', engine, if_exists='replace', index=False)
    dim_date_ship.to_sql('DIM: Date Ship', engine, if_exists='replace', index=False)
    fact_sales.to_sql('Fact: Sales', engine, if_exists='replace', index=False)
    sales_forecast.to_sql('SalesForecast', engine, if_exists='replace', index=False)
except SQLAlchemyError as e:
    print("Error occurred:", e)
    engine.dispose()


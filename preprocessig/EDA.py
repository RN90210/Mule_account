import pandas as pd

file_path = r'/Users/samarth/Desktop/AML/Mule_account/data/HI-Small_Trans.csv'
chunk_size = 500000  # Adjust this (500k rows is usually a safe sweet spot)

# 1. Get Column Names and Initial Info quickly
df_preview = pd.read_csv(file_path, nrows=5)
columns = df_preview.columns
print(f"Columns found: {list(columns)}")

# Initialize containers for our global stats
total_rows = 0
null_counts = pd.Series(0, index=columns)
value_counts_dict = {col: pd.Series(dtype='int64') for col in columns}

print("\n--- Processing File in Chunks ---")

# 2. Start the Loop
# Using chunksize returns an 'iterator' instead of a full DataFrame
for i, chunk in enumerate(pd.read_csv(file_path, chunksize=chunk_size)):
    total_rows += len(chunk)
    
    # Update Null Counts
    null_counts += chunk.isnull().sum()
    
    # Update Value Counts for each column
    for col in columns:
        counts = chunk[col].value_counts()
        value_counts_dict[col] = value_counts_dict[col].add(counts, fill_value=0)
    
    print(f"Finished chunk {i+1} (Rows processed: {total_rows:,})", end='\r')

print("\n\n--- FINAL EDA RESULTS ---")

# Final outputs
print(f"Total Shape: ({total_rows}, {len(columns)})")

print("\n--- Missing Values ---")
print(null_counts)

print("\n--- Value Counts (Top 10 per column) ---")
for col in columns:
    print(f"\nColumn: {col}")
    # Sort after merging all chunks and show top 10
    print(value_counts_dict[col].sort_values(ascending=False).head(10))
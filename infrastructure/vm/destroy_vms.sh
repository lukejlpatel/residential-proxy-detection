#!/bin/bash

# Navigate to the terraform directory
cd "$(dirname "$0")/terraform" || exit 1

# Run terraform destroy after reviewing the plan
echo "Destroying all Terraform-managed resources..."
terraform destroy

# Check if the destroy command was successful
if [ $? -eq 0 ]; then
  echo "All resources have been successfully destroyed."

  # Delete vm_ips.json and proxies.json
  echo "Deleting vm_ips.json and proxies.json..."
  rm -f ../vm_ips.json ../proxies.json
  echo "Files deleted successfully."
else
  echo "Failed to destroy resources. Please check the Terraform logs for details."
  exit 1
fi
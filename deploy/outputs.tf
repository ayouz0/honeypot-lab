output "public_ip" {
  value = oci_core_instance.hp.public_ip
}

output "admin_ssh" {
  value = "ssh -p 22222 ubuntu@${oci_core_instance.hp.public_ip}"
}

output "grafana_tunnel" {
  value = "ssh -p 22222 -L 3000:localhost:3000 ubuntu@${oci_core_instance.hp.public_ip}  then open http://localhost:3000"
}

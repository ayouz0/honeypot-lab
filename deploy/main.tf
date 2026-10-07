terraform {
  required_version = ">= 1.6"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = "~> 6.0"
    }
  }
}

provider "oci" {
  tenancy_ocid     = var.tenancy_ocid
  user_ocid        = var.user_ocid
  fingerprint      = var.fingerprint
  private_key_path = var.private_key_path
  region           = var.region
}

# everything here fits in the always free tier: 1 ampere A1 vm (1 ocpu, 6gb), 1 vcn, 1 public ip

resource "oci_core_vcn" "hp" {
  compartment_id = var.compartment_ocid
  cidr_blocks    = ["10.42.0.0/16"]
  display_name   = "honeypot"
  dns_label      = "honeypot"
}

resource "oci_core_internet_gateway" "hp" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.hp.id
  display_name   = "honeypot-igw"
}

resource "oci_core_route_table" "hp" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.hp.id
  route_rules {
    destination       = "0.0.0.0/0"
    network_entity_id = oci_core_internet_gateway.hp.id
  }
}

resource "oci_core_security_list" "hp" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.hp.id
  display_name   = "honeypot"

  egress_security_rules {
    destination = "0.0.0.0/0"
    protocol    = "all"
  }

  # the bait: open to the whole internet
  dynamic "ingress_security_rules" {
    for_each = [22, 80]
    content {
      protocol = "6"
      source   = "0.0.0.0/0"
      tcp_options {
        min = ingress_security_rules.value
        max = ingress_security_rules.value
      }
    }
  }

  # the real door: only from my ip
  ingress_security_rules {
    protocol = "6"
    source   = var.admin_cidr
    tcp_options {
      min = 22222
      max = 22222
    }
  }
}

resource "oci_core_subnet" "hp" {
  compartment_id    = var.compartment_ocid
  vcn_id            = oci_core_vcn.hp.id
  cidr_block        = "10.42.1.0/24"
  route_table_id    = oci_core_route_table.hp.id
  security_list_ids = [oci_core_security_list.hp.id]
  dns_label         = "pub"
}

data "oci_identity_availability_domains" "ads" {
  compartment_id = var.tenancy_ocid
}

data "oci_core_images" "ubuntu" {
  compartment_id           = var.compartment_ocid
  operating_system         = "Canonical Ubuntu"
  operating_system_version = "22.04"
  shape                    = "VM.Standard.A1.Flex"
  sort_by                  = "TIMECREATED"
  sort_order               = "DESC"
}

resource "oci_core_instance" "hp" {
  compartment_id      = var.compartment_ocid
  availability_domain = data.oci_identity_availability_domains.ads.availability_domains[0].name
  display_name        = "web-prod-02" # same name the fake shell uses
  shape               = "VM.Standard.A1.Flex"

  shape_config {
    ocpus         = 1
    memory_in_gbs = 6
  }

  source_details {
    source_type = "image"
    source_id   = data.oci_core_images.ubuntu.images[0].id
  }

  create_vnic_details {
    subnet_id        = oci_core_subnet.hp.id
    assign_public_ip = true
  }

  metadata = {
    ssh_authorized_keys = var.ssh_public_key
    user_data           = base64encode(templatefile("${path.module}/cloud-init.yaml", { repo_url = var.repo_url }))
  }
}

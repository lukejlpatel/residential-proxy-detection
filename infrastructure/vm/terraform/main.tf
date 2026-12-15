terraform {
  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.0"
    }
  }
}

provider "digitalocean" {
  token = var.do_token
}

resource "digitalocean_droplet" "web_nyc" {
  name   = "my-droplet-nyc"
  region = "nyc3"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_droplet" "web_ams" {
  name   = "my-droplet-ams"
  region = "ams3"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_droplet" "web_sfo" {
  name   = "my-droplet-sfo"
  region = "sfo3"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_droplet" "web_sgp" {
  name   = "my-droplet-sgp"
  region = "sgp1"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_droplet" "web_lon" {
  name   = "my-droplet-lon"
  region = "lon1"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_droplet" "web_fra" {
  name   = "my-droplet-fra"
  region = "fra1"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_droplet" "web_tor" {
  name   = "my-droplet-tor"
  region = "tor1"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_droplet" "web_blr" {
  name   = "my-droplet-blr"
  region = "blr1"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_droplet" "web_syd" {
  name   = "my-droplet-syd"
  region = "syd1"
  size   = "s-2vcpu-4gb"
  image  = "ubuntu-22-04-x64"
  ssh_keys = [digitalocean_ssh_key.default.id]
}

resource "digitalocean_project_resources" "assign_droplets" {
  project = "e8e1c0b7-f9f7-41bb-9625-9a16a1881c54"
  resources = [
    digitalocean_droplet.web_nyc.urn,
    digitalocean_droplet.web_ams.urn,
    digitalocean_droplet.web_sfo.urn,
    digitalocean_droplet.web_sgp.urn,
    digitalocean_droplet.web_lon.urn,
    digitalocean_droplet.web_fra.urn,
    digitalocean_droplet.web_tor.urn,
    digitalocean_droplet.web_blr.urn,
    digitalocean_droplet.web_syd.urn
  ]
}

resource "digitalocean_ssh_key" "default" {
  name       = "default-ssh-key"
  public_key = file("~/.ssh/id_rsa.pub")
}

output "droplet_ips" {
  value = {
    nyc = digitalocean_droplet.web_nyc.ipv4_address,
    ams = digitalocean_droplet.web_ams.ipv4_address,
    sfo = digitalocean_droplet.web_sfo.ipv4_address,
    sgp = digitalocean_droplet.web_sgp.ipv4_address,
    lon = digitalocean_droplet.web_lon.ipv4_address,
    fra = digitalocean_droplet.web_fra.ipv4_address,
    tor = digitalocean_droplet.web_tor.ipv4_address,
    blr = digitalocean_droplet.web_blr.ipv4_address,
    syd = digitalocean_droplet.web_syd.ipv4_address
  }
}
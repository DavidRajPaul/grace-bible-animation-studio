"""Deterministic 2D prop/socket attachment with explicit handoff and release.
A contact transform is not proof of finger wrapping or physical grip.
"""
from dataclasses import dataclass
from math import cos,sin,hypot,isfinite

@dataclass(frozen=True)
class Transform:
    x:float; y:float; angle:float=0.
    def __post_init__(self):
        if not all(map(isfinite,(self.x,self.y,self.angle))):raise ValueError('nonfinite transform')
    def apply(self,p):
        c,s=cos(self.angle),sin(self.angle);return self.x+c*p[0]-s*p[1],self.y+s*p[0]+c*p[1]
    def inverse_point(self,p):
        c,s=cos(self.angle),sin(self.angle);x,y=p[0]-self.x,p[1]-self.y;return c*x+s*y,-s*x+c*y

class Prop:
    def __init__(self,pose,socket):
        self.pose=pose;self.socket=tuple(socket);self.owner=None;self.local_angle=0.
    def contact(self):return self.pose.apply(self.socket)
    def attach(self,owner,hand,tolerance=2.):
        if not owner or self.owner is not None:raise ValueError('invalid ownership transition')
        if tolerance<0 or hypot(self.contact()[0]-hand.x,self.contact()[1]-hand.y)>tolerance:raise ValueError('hand not in contact')
        self.owner=owner;self.local_angle=self.pose.angle-hand.angle;self.follow(owner,hand)
    def follow(self,owner,hand):
        if owner!=self.owner or owner is None:raise ValueError('not owner')
        angle=hand.angle+self.local_angle;c,s=cos(angle),sin(angle);x,y=self.socket;self.pose=Transform(hand.x-c*x+s*y,hand.y-s*x-c*y,angle)
    def transfer(self,owner,receiver,hand,tolerance=2.):
        if owner!=self.owner or not receiver or receiver==owner:raise ValueError('invalid transfer')
        if tolerance<0 or hypot(self.contact()[0]-hand.x,self.contact()[1]-hand.y)>tolerance:raise ValueError('receiver not in contact')
        self.owner=receiver;self.local_angle=self.pose.angle-hand.angle;self.follow(receiver,hand)
    def release(self,owner):
        if owner!=self.owner or owner is None:raise ValueError('not owner')
        self.owner=None
        return self.pose

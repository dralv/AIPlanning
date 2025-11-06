(define (problem p2)
  (:domain campus-logistics)
  (:objects
    p1 p2 - package
    t1 t2 - truck
    a1 a2 - airplane
    la1 la2 - location
    lb1 lb2 - location
    ca cb - city
  )
  (:init
    (package p1) (package p2)
    (truck t1) (truck t2)
    (airplane a1) (airplane a2)
    (city ca) (city cb)
    (in-city la1 ca) (in-city la2 ca)
    (in-city lb1 cb) (in-city lb2 cb)
    (airport la2) (airport lb1)
    (at p1 la1) (at p2 la2)
    (at t1 la1) (at t2 lb1)
    (at a1 la2) (at a2 lb1)
  )
  (:goal
    (and
      (at p1 lb2)
      (at p2 la1)
    )
  )
)
